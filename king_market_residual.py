"""M53: market-offset conditional fair value; historical execution research only."""
import gzip,hashlib,json,math
from collections import Counter
from pathlib import Path
import numpy as np
from scipy.special import expit,logit
from scipy.optimize import minimize
import king_adverse_value as incumbent
from king_value import select
from residual import EXPECTED_MODEL

STRENGTHS=(.25,.5,1.)
PENALTY=20.
CAP=2.

def anchored(p,delta,strength):
    if not all(math.isfinite(x) for x in (p,delta,strength)) or not 0<p<1 or not 0<=strength<=1:
        raise ValueError('Invalid anchored probability')
    return float(expit(logit(p)+strength*max(-CAP,min(CAP,delta))))

def fit_offset(xs,market,ys,weights):
    x=np.asarray(xs,dtype=float); p=np.asarray(market,dtype=float)
    y=np.asarray(ys,dtype=float); w=np.asarray(weights,dtype=float)
    if x.ndim!=2 or len(x)==0 or any(a.shape!=(len(x),) for a in (p,y,w)) or not all(np.isfinite(a).all() for a in (x,p,y,w)) or np.any((p<=0)|(p>=1)) or np.any((y!=0)&(y!=1)) or np.any(w<=0):
        raise ValueError('Invalid offset fit')
    center=np.average(x,axis=0,weights=w)
    scale=np.sqrt(np.average((x-center)**2,axis=0,weights=w))
    scale=np.where(scale>1e-10,scale,1.)
    z=np.column_stack((np.ones(len(x)),(x-center)/scale)); off=logit(p)
    def objective(b):
        v=off+z@b
        value=np.sum(w*(np.logaddexp(0,v)-y*v))+.5*PENALTY*(b@b)
        grad=z.T@(w*(expit(v)-y))+PENALTY*b
        return float(value),grad
    opt=minimize(objective,np.zeros(z.shape[1]),jac=True,method='L-BFGS-B',options={'ftol':1e-12,'gtol':1e-8,'maxiter':1000})
    if not opt.success or not np.isfinite(opt.x).all(): raise ValueError('Offset optimization failed: '+str(opt.message))
    return center,scale,opt.x

def predict_offset(model,x,p,strength):
    center,scale,b=model
    z=(np.asarray(x,dtype=float)-center)/scale
    if z.shape!=center.shape or not np.isfinite(z).all(): raise ValueError('Invalid residual features')
    return anchored(p,float(b[0]+z@b[1:]),strength)

def verify_controls(current,prior):
    for key in ('coverage','qualified','selected_policy'):
        if current[key]!=prior[key]: raise ValueError('M52 reproduction mismatch '+key)
    if current['results'].keys()!=prior['results'].keys(): raise ValueError('M52 result partitions differ')
    for part,rs in current['results'].items():
        if rs.keys()!=prior['results'][part].keys(): raise ValueError('M52 result policies differ')
        for key,now in rs.items():
            old=prior['results'][part][key]
            if isinstance(now,dict):
                if now!=old: raise ValueError('M52 no-trade mismatch')
                continue
            if len(now)!=len(old): raise ValueError('M52 scenario mismatch')
            for a,b in zip(now,old):
                for f in ('reserve','screen','trades','proposed'):
                    if a[f]!=b[f]: raise ValueError('M52 control mismatch '+f)
                if abs(a['pnl']-b['pnl'])>1e-8: raise ValueError('M52 P&L mismatch')
    return True

def fit_residual(rows,route,reserve,mode):
    xs=[]; ps=[]; ys=[]; ids=[]
    for r in rows:
        for a in r['sides']:
            o=a['routes'][reserve].get(route)
            x=incumbent.feature(a['event'],a['pre'],route,reserve,mode)
            if o is None or x is None or o['through'] is not True: continue
            xs.append(x); ps.append(a['event']['market']); ys.append(o['won']); ids.append(r['ticker'])
    if len(set(ids))<100 or min(sum(ys),len(ys)-sum(ys))<10 or len({r['observed']//86400 for r in rows})<7: return None
    cnt=Counter(ids)
    return fit_offset(xs,ps,ys,[1/cnt[t] for t in ids])

def residual_options(rows,support_models,residuals,reserve,mode,strength,route_mode='mixed'):
    out=[]
    for r in rows:
        opts=[]
        for a in r['sides']:
            for route in incumbent.ROUTES:
                if route_mode!='mixed' and route!=route_mode: continue
                o=a['routes'][reserve].get(route)
                x=incumbent.feature(a['event'],a['pre'],route,reserve,mode)
                m=support_models.get((mode,route,reserve))
                model=residuals.get((mode,route,reserve))
                if o is None or x is None or m is None or (strength and model is None): continue
                s=incumbent.predict_binary(m[0],x)
                p=a['event']['market'] if strength==0 else predict_offset(model,x,a['event']['market'],strength)
                opts.append(dict(o,s=s,w=s*p))
        out.append(dict(ticker=r['ticker'],observed=r['observed'],settled=r['settled'],options=opts))
    return out

def research(parts,support_models,m52,prior):
    models={(m,r,s):fit_residual(parts['fit'],r,s,m) for m in incumbent.MODES for r in incumbent.ROUTES for s in incumbent.RESERVES}
    cache={}
    def report(part,mode,strength,margin,specs,route='mixed'):
        out=[]
        for reserve,screen in specs:
            k=(part,mode,strength,reserve,route)
            if k not in cache: cache[k]=residual_options(parts[part],support_models,models,reserve,mode,strength,route)
            out.append(dict(reserve=reserve,screen=screen,**incumbent.replay(cache[k],margin,screen)))
        return out
    idx={}; validation={}; eligible={}
    for mode in incumbent.MODES:
        for strength in STRENGTHS:
            for margin in incumbent.MARGINS:
                key=f'{mode}:{strength}:{margin}'; idx[key]=(mode,strength,margin)
                c=report('calibration',*idx[key],incumbent.SCENARIOS)
                v=report('validation',*idx[key],incumbent.SCENARIOS)
                passed=m52['coverage_gate'] and incumbent.qualify(c) and incumbent.qualify(v)
                validation[key]=dict(calibration=c,scenarios=v,qualified=passed)
                if passed: eligible[key]=dict(scenarios=v)
    selected=select(eligible)
    reproduced=verify_controls(m52,prior)
    results={}
    for part in ('test','extension'):
        rs=dict(m52_raw=m52['results'][part]['raw'],m52_market=m52['results'][part]['fixed_market'],
            m52_full=m52['results'][part]['fixed_full'],
            anchor_market=report(part,'market',0.,.01,incumbent.STRESS),
            anchor_full=report(part,'full',0.,.01,incumbent.STRESS),
            fixed_market=report(part,'market',.5,.01,incumbent.STRESS),
            fixed_full=report(part,'full',.5,.01,incumbent.STRESS),
            fixed_full_quarter=report(part,'full',.25,.01,incumbent.STRESS),
            fixed_full_unshrunk=report(part,'full',1.,.01,incumbent.STRESS),
            fixed_full_immediate=report(part,'full',.5,.01,incumbent.STRESS,'immediate'),
            fixed_full_passive=report(part,'full',.5,.01,incumbent.STRESS,'passive'),
            selected=report(part,*idx[selected],incumbent.STRESS) if selected else dict(trades=0,pnl=0.),
            no_trade=dict(trades=0,pnl=0.))
        results[part]=rs
    return dict(scope='Reused historical execution-support proxy; no actual fills or promotion',coverage=m52['coverage'],
        coverage_gate=m52['coverage_gate'],m52_baseline_reproduced=reproduced,fit_cutoff=m52['fit_cutoff'],
        penalty=PENALTY,logit_cap=CAP,models={f'{m}:{r}:{s}':v is not None for (m,r,s),v in models.items()},
        policies=len(idx),qualified=len(eligible),selected_policy=selected,validation=validation,results=results)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    def read(p): return json.loads(Path(p).read_text())
    prior=read('m52-input/king_adverse_value_report.json')
    with gzip.open('m36-input/king_dynamic_windows.jsonl.gz','rt',encoding='utf-8') as f:
        report=incumbent.evaluate(read('m34-input/king_late_report.json'),read('horizon-input/horizon_quotes.json'),
            (json.loads(line) for line in f),sorted(read('synchronized_rows.json'),key=lambda r:r['observed']),
            read('synchronized_report.json')['archive_end'],cutoff,read('m51-input/king_execution_evidence_report.json'),
            research_hook=lambda parts,models,baseline:research(parts,models,baseline,prior))
    Path('king_market_residual_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    summary={k:v for k,v in report.items() if k not in ('validation','results')}
    summary['results']={p:{k:[{f:x[f] for f in ('reserve','screen','trades','proposed','pnl','roi','ci_low','expected','predicted_supported_win','supported_win_rate','drawdown')} for x in v] if isinstance(v,list) else v for k,v in rs.items()} for p,rs in report['results'].items()}
    print('M53_SUMMARY',json.dumps(summary,allow_nan=False),flush=True)

if __name__=='__main__': main()
