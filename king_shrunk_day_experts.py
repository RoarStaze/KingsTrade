"""M198: fixed partial pooling of historical earlier-day conditional logits."""
import argparse,json
from pathlib import Path
import numpy as np
from scipy.special import expit,logit
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized,replay
from king_economic_weight import fit_conditional
from king_month_experts import ensembles,aggregates,predict_vector,describe
from king_day_experts import earlier_days,qualified,NAMES
M196_SHA='c70fa7e1ccce54b2f5367998627bba4db8512bc8bc2bf102a38463ab8143f83c'
M189_SHA='ae5539925055944939a8a70c02a70277344482dac4ac520de224fab4a472f2a9'
NEW=('shrunk_mean','shrunk_median','shrunk_lower_quartile')

def shrink(expert,pooled,counts):
    e,p,n=np.asarray(expert,float),np.asarray(pooled,float),np.asarray(counts,float)
    if e.ndim!=2 or e.shape[1:]!=p.shape or n.shape!=(e.shape[0],) or not np.isfinite(e).all() or not np.isfinite(p).all() or not np.isfinite(n).all() or np.any(n<=0) or np.any((e<0)|(e>1)) or np.any((p<0)|(p>1)):
        raise ValueError('Invalid earlier expert evidence')
    a=logit(np.clip(p,1e-6,1-1e-6));b=logit(np.clip(e,1e-6,1-1e-6))
    return expit(a+(n/(n+500.))[:,None]*(b-a))

def shrunk_rows(base,models,pooled,counts):
    x=[o['x'][:8] for r in base for o in r['options']]
    if not x:return {k:[dict(r,options=[]) for r in base] for k in NEW}
    p=np.vstack([predict_vector(m,x) for m in models]);a=aggregates(shrink(p,predict_vector(pooled,x),counts))
    out={'shrunk_'+k:[] for k in a};j=0
    for r in base:
        v=r['options']
        for k,vv in a.items():out['shrunk_'+k].append(dict(r,options=[dict(o,p=float(vv[j+i])) for i,o in enumerate(v)]))
        j+=len(v)
    if j!=len(x):raise ValueError('Unmatched output')
    return out

def run(root,late,prior):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Historical fixed shrinkage of earlier-day predictions, no independent holdout or actual fills.',
             source_sha=SOURCE_SHA,m196_sha=M196_SHA,m189_sha=M189_SHA,fees={},no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        pred={k:[] for k in (*NAMES,*NEW)};allbase=[];coverage={}
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo);tr0=[p for p in orig if eligible(p,t)];ta0=[p for p in orig if t<=p[0]['close']<t+86400]
            if len(tr0)<500 or days(tr0)<7:raise ValueError('Insufficient earlier coverage')
            tr=[resized(p[1],ev[p[1]['close']],fee) for p in tr0];tr=[p for p in tr if p['options']]
            ta=[resized(p[1],ev[p[1]['close']],fee) for p in ta0]
            if dict(train=len(tr),matched=len(ta))!=late['fees'][fee]['coverage'][lo]:raise ValueError('M189 cohort mismatch')
            n,s,w=fit_fixed(tr);base=probabilities(ta,(n,s,w));allbase.extend(base)
            groups={k:v for k,v in earlier_days(tr,t).items() if qualified(v)}
            info=dict(groups=sorted(groups),matched=len(ta));ref=prior['fees'][fee]['coverage'][lo]
            if any(info[k]!=ref[k] for k in info):raise ValueError('M196 cohort mismatch')
            if len(groups)<5:
                if 'qualification' not in ref:raise ValueError('M196 qualification mismatch')
                coverage[lo]=dict(info,qualification=ref['qualification']);continue
            pool=[p for k in sorted(groups) for p in groups[k]];m,_=fit_conditional(pool,0)
            fits=[fit_conditional(groups[k],0) for k in sorted(groups)]
            models=[z[0] for z in fits];counts=[z[1]['rows'] for z in fits]
            ens,spread=ensembles(base,models)
            if spread!=ref['expert_mean_std']:raise ValueError('M196 expert spread mismatch')
            p=dict(factorized=base,pooled_days=probabilities(ta,(n,s,m)),**ens,**shrunk_rows(base,models,m,counts))
            coverage[lo]=dict(info,earlier_support_counts=counts)
            for k in pred:pred[k].extend(p[k])
            print(lo,fee,{k:(replay(p[k])['supported'],replay(p[k])['wins'],replay(p[k])['pnl']) for k in NEW},flush=True)
        if json.loads(json.dumps(replay(allbase)))!=prior['fees'][fee]['all_base']:raise ValueError('M196 exact baseline replay mismatch')
        for k in NAMES:
            if json.loads(json.dumps(replay(pred[k])))!=prior['fees'][fee]['continuous']['results'][k]['replay']:raise ValueError('M196 exact expert replay mismatch')
        out['fees'][fee]=dict(coverage=coverage,continuous=describe(pred,"pooled_days"))
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','m189-report','m196-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.m189_report,M189_SHA),checked(a.m196_report,M196_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
