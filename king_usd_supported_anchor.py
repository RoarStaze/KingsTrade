"""M175: USD/USDT market-anchor comparison on existing print-support archives."""
import argparse,json,math
from pathlib import Path
from datetime import datetime
from scipy.special import ndtr,expit
from king_pooled_joint import SPECS
from king_monotone_price import load,sigmoid
from king_quote_calibration import checked
from king_paired_walkforward import ts
from king_reverse_factorization import market_example,market_inputs,fit_reverse,decode,summarize
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,predict_binary
from king_debit_cap import FEE,resized
from king_aug_micro_context import count_days,eligible_single
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_market_intercept import fit_intercept
from king_octnov_usd_forecast import normalize
from king_source_direction import scores
from king_coinflip_diagnostic import paired_bootstrap
BLOCKS=(('2026-04-15','2026-05-01'),('2026-08-01','2026-08-23'),('2026-08-23','2026-08-31'),('2026-11-28','2026-12-03'))
TOKENS=('April_Strike_Tail','Joint_Support','Frozen_Replication','Print_Support')
NAMES=('base','raw','intercept','usdt_anchor','usd_anchor')

def source_features(v):
    r=v['row'];f=r['full'];u=v['usd'];g=v['gap'];s=v['sigma']
    if len(f)!=28 or len(u)!=41 or u[:28]!=f or not all(math.isfinite(x) for x in (*u,g,s)):
        raise ValueError('Invalid USD source identity')
    if not math.isclose(g,u[29],rel_tol=1e-10,abs_tol=1e-12) or not math.isclose(g,u[28]+f[22],rel_tol=1e-10,abs_tol=1e-12) or not math.isclose(s,f[15],rel_tol=1e-10,abs_tol=1e-12):
        raise ValueError('Invalid normalized source gap')
    return normalize(f[14],s),normalize(g,s)

def source_map(root):
    data={};cov={};allraw=0
    for name,sha,lo,hi,count,_ in SPECS:
        if not any(name.startswith(t) for t in TOKENS):continue
        d=checked(root/('KalshiEdge_BTC480_'+name+'.json'),sha)
        raw=[x for a in d['days'].values() for x in a['data']] if 'days' in d else d['data']
        if len(raw)!=count:raise ValueError('Invalid source archive count')
        allraw+=len(raw);cov[name]=dict(sha=sha,count=count)
        for r in raw:
            c=datetime.fromisoformat(r['row']['close']).timestamp()
            if not ts(lo)<=c<ts(hi) or c in data:raise ValueError('Unexpected source close')
            data[c]=source_features(r)
    if allraw!=6125 or len(cov)!=4:raise ValueError('Unexpected USD archive universe')
    return data,cov

def model_fit(rows,src):
    xy=[market_example(r,8) for r in rows];x=[v[0] for v in xy];y=[v[1] for v in xy]
    m=fit_reverse(rows,8)
    if m is None:return None
    b=fit_intercept([v[0] for v in x],y)
    mods={k:fit_anchor([[v[0],src[r['close']][i]] for r,v in zip(rows,x)],y) for k,i in (('usdt_anchor',0),('usd_anchor',1))}
    if any(v is None for v in mods.values()):return None
    _,_,w,l=m
    return b,mods,w,l

def predict(rows,src,m):
    b,mods,w,l=m;pred={k:[] for k in NAMES if k!='base'};fc=[]
    for r in rows:
        x=market_inputs(r,8);opts={k:[] for k in pred}
        if x is not None:
            y=market_example(r,8)[1];g,u=src[r['close']]
            if not math.isclose(x[4],g,rel_tol=1e-10,abs_tol=1e-12):raise ValueError('M70 USDT gap mismatch')
            p=dict(raw=sigmoid(x[0]),intercept=float(expit(x[0]+b)),usdt_anchor=anchor_predict([x[0],g],mods['usdt_anchor']),usd_anchor=anchor_predict([x[0],u],mods['usd_anchor']))
            fc.append(dict(close=r['close'],yes=y,usdt_normal=float(ndtr(g)),usd_normal=float(ndtr(u)),**p))
            st=[(o,predict_binary(w,o['x'][:8]),predict_binary(l,o['x'][:8])) for o in r['options']]
            for k,q in p.items():
                for o,sw,sl in st:
                    z=q if o['side']=='yes' else 1-q;s,v=decode(z,sw,sl);opts[k].append(dict(o,p=v,s=s))
        for k in pred:pred[k].append(dict(r,options=opts[k]))
    return pred,fc

def compare(pred,fc):
    y=[r['yes'] for r in fc];d=[r['close']//86400 for r in fc];p=[r['raw'] for r in fc];i=[r['intercept'] for r in fc]
    names=(*[k for k in NAMES if k!='base'],'usdt_normal','usd_normal')
    return dict(results={k:summarize(v) for k,v in pred.items()},accuracy={k:scores(y,[r[k] for r in fc]) for k in names},
                paired_forecast={k:paired_bootstrap(y,[r[k] for r in fc],p,d) for k in names if k!='raw'},
                paired_vs_intercept={k:paired_bootstrap(y,[r[k] for r in fc],i,d) for k in ('usdt_anchor','usd_anchor')},
                paired_value={k:paired(pred['intercept'],v) for k,v in pred.items() if k!='intercept'})

def run(root):
    rows,ev,cov=load(root);src,sc=source_map(root)
    eligible=[r for r in rows if r['close'] in src]
    if len(eligible)!=sum(cov[k]['matched'] for k in sc):raise ValueError('M70 source match coverage mismatch')
    out=dict(scope='Historical USD print-support archive market-anchor comparison, reused outcomes, no independent proof or actual fills.',source_archive=sc,matched=len(eligible),blocks={},continuous={},no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in eligible];allpred={k:[] for k in NAMES};fc=[]
        for lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b]
            n=sum(bool(p['options']) for p in ta);nd=count_days([p for p in ta if p['options']])
            block=dict(train=len(tr),train_days=count_days(tr),target=len(ta),feasible=n,target_days=nd);out['blocks'].setdefault(lo,{})[fee]=block
            if len(tr)<1000 or count_days(tr)<7 or n<200 or nd<4:block['qualification']='INSUFFICIENT_MATCHED_COVERAGE';continue
            m=model_fit(tr,src)
            if m is None:block['qualification']='INSUFFICIENT_MATCHED_SUPPORTED_STATES';continue
            pp,f=predict(ta,src,m);pp['base']=probabilities(ta,fit(tr,8))
            block.update(compare(pp,f));fc.extend(f)
            for k in NAMES:allpred[k].extend(pp[k])
            print(lo,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],block['accuracy'].get(k,{}).get('accuracy')) for k,v in block['results'].items()},flush=True)
        if fc:out['continuous'][fee]=compare(allpred,fc)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
