"""M194: prior-month conditional settlement experts, historical only."""
import argparse,json
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
from king_monotone_price import load,BLOCKS
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized,replay
from king_economic_weight import fit_conditional,errors,paired_dollars,PRIOR_SHA
from king_reverse_factorization import summarize
from king_conditional_price_band import conditional_scores
NAMES=('factorized','pooled_months','mean','median','lower_quartile')

def month(t):return datetime.fromtimestamp(t,timezone.utc).strftime('%Y-%m')

def completed_months(rows,cutoff):
    m=month(cutoff);g={}
    for r in rows:
        k=month(r['close'])
        if k<m:g.setdefault(k,[]).append(r)
    return g

def qualifies(rows):
    a=[(r,o) for r in rows for o in r['options'] if o['supported']]
    y=[o['won'] for _,o in a]
    return len(y)>=500 and min(sum(y),len(y)-sum(y))>=20 and len({int(r['close']//86400) for r,_ in a})>=7

def aggregates(p):
    p=np.asarray(p,float)
    if p.ndim!=2 or p.shape[0]<3 or not np.isfinite(p).all() or np.any((p<0)|(p>1)):
        raise ValueError('Invalid prior-month probability matrix')
    return dict(mean=p.mean(axis=0),median=np.median(p,axis=0),lower_quartile=np.quantile(p,.25,axis=0))

def predict_vector(m,x):
    if isinstance(m,float):return np.full(len(x),m)
    return m.predict_proba(x)[:,1]

def ensembles(base,models):
    x=[o['x'][:8] for r in base for o in r['options']]
    if not x:return {k:[dict(r,options=[]) for r in base] for k in NAMES[2:]},None
    p=np.vstack([predict_vector(m,x) for m in models]);a=aggregates(p)
    out={k:[] for k in a};j=0
    for r in base:
        v=r['options'];n=len(v)
        for k,pred in a.items():
            out[k].append(dict(r,options=[dict(o,p=float(pred[j+i])) for i,o in enumerate(v)]))
        j+=n
    if j!=len(x):raise ValueError('Unmatched output')
    return out,float(np.mean(np.std(p,axis=0)))

def describe(pred,pooled_key="pooled_months"):
    return dict(results={k:summarize(v) for k,v in pred.items()},
                conditional_scores={k:conditional_scores(v) for k,v in pred.items()},
                dollar_errors={k:errors(v) for k,v in pred.items()},
                paired_unit={k:paired(pred[pooled_key],pred[k]) for k in pred if k!=pooled_key},
                paired_dollar={k:paired_dollars(pred[pooled_key],pred[k]) for k in pred if k!=pooled_key})

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M137 archive coverage mismatch')
    out=dict(scope='Earlier-month conditional settlement experts on previously examined markets; not independent or actual fills.',
             archive_coverage=cov,prior_sha=PRIOR_SHA,blocks={},continuous={},no_trade=dict(trades=0,pnl=0.),
             authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in rows];allpred={k:[] for k in NAMES}
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b];ref=prior['blocks'][tag][fee]
            if 'qualification' in ref:continue
            if len(tr)!=ref['train'] or len(ta)!=ref['evaluation_markets'] or count_days(tr)!=ref['train_days']:raise ValueError('M137 cohort mismatch')
            months={k:v for k,v in completed_months(tr,a).items() if qualifies(v)}
            info=dict(experts=sorted(months),train_counts={k:len(v) for k,v in months.items()},target=len(ta))
            if len(months)<3:
                out['blocks'].setdefault(tag,{})[fee]=dict(info,qualification='INSUFFICIENT_COMPLETED_MONTHS');continue
            n,s,w=fit(tr,8);base=probabilities(ta,(n,s,w))
            if json.loads(json.dumps(replay(base)))!=ref['results']['factorized']['replay']:raise ValueError('M137 exact factorized mismatch')
            pooled=[p for k in sorted(months) for p in months[k]];pm,_=fit_conditional(pooled,0)
            models=[fit_conditional(months[k],0)[0] for k in sorted(months)]
            ens,spread=ensembles(base,models)
            pred=dict(factorized=base,pooled_months=probabilities(ta,(n,s,pm)),**ens)
            block=describe(pred);block.update(info,expert_mean_std=spread);out['blocks'].setdefault(tag,{})[fee]=block
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,info,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],block['dollar_errors'][k]['joint_dollar_mse']) for k,v in block['results'].items()},flush=True)
        if allpred['factorized']:out['continuous'][fee]=describe(allpred)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
