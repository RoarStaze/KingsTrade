"""M178: fixed partially pooled price-band support-conditional calibration."""
import argparse,json,math
from pathlib import Path
import numpy as np
from scipy.special import expit
from scipy.optimize import minimize
from king_monotone_price import load,BLOCKS,sigmoid,fit_calibrators,replace_probability,price_samples
from king_reverse_factorization import summarize
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,predict_binary
from king_debit_cap import FEE,resized,replay
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts
PRIOR_SHA='7babf4b99891bc8c01c77a67c4f50b051eb1a0687464fdbd40bd06bdb544c963'
NAMES=('factorized','raw_market','logistic_market','isotonic_market','price_band')

def price_band(logit):
    p=sigmoid(logit)
    return 0 if p<.1 else 1 if p<.3 else 2 if p<.7 else 3 if p<.9 else 4

def fit_band(x,y,w):
    x=np.asarray(x,float);y=np.asarray(y,float);w=np.asarray(w,float)
    if len(y)<40 or min(y.sum(),len(y)-y.sum())<20 or x.shape!=y.shape or y.shape!=w.shape or not np.isfinite(w).all() or np.any(w<=0):raise ValueError('Insufficient earlier supported outcomes')
    z=np.column_stack((np.ones(len(x)),np.eye(5)[[price_band(v) for v in x]]))
    def obj(b):
        q=x+z@b
        return float(np.dot(w,np.logaddexp(0,q)-y*q)+30*(b@b)),z.T@(w*(expit(q)-y))+60*b
    m=minimize(obj,np.zeros(6),jac=True,method='L-BFGS-B')
    if not m.success or not np.isfinite(m.x).all():raise ValueError('Price-band fit failed')
    return m.x

def predict_band(x,m):return float(expit(x+m[0]+m[1+price_band(x)]))

def conditional_scores(rows):
    p=[];y=[];w=[]
    for r in rows:
        v=[o for o in r['options'] if o['supported']]
        for o in v:p.append(o['p']);y.append(o['won']);w.append(1/len(v))
    p=np.asarray(p);y=np.asarray(y);w=np.asarray(w);q=np.clip(p,1e-6,1-1e-6)
    if not len(p):return dict(count=0,accuracy=None,brier=None,logloss=None)
    return dict(count=len(p),accuracy=float(np.average((p>=.5)==(y==1),weights=w)),
                brier=float(np.average((p-y)**2,weights=w)),logloss=float(np.average(-(y*np.log(q)+(1-y)*np.log1p(-q)),weights=w)))

def exact(pred,ref):
    for k in NAMES[:-1]:
        if json.loads(json.dumps(replay(pred[k])))!=ref[k]['replay']:raise ValueError('M137 exact comparator mismatch')

def describe(pred):
    return dict(results={k:summarize(v) for k,v in pred.items()},conditional_scores={k:conditional_scores(v) for k,v in pred.items()},
                paired={k:paired(pred['price_band'],v) for k,v in pred.items() if k!='price_band'})

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M137 cohort mismatch')
    out=dict(scope='Historical earlier-only fixed partially pooled support-conditional price calibration. Not actual fills, independent evidence or promotion.',prior_sha=PRIOR_SHA,archive_coverage=cov,blocks={},continuous={},no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        allpred={k:[] for k in NAMES};r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b];ref=prior['blocks'][tag][fee]
            if 'qualification' in ref:continue
            if len(tr)!=ref['train'] or len(ta)!=ref['evaluation_markets'] or count_days(tr)!=ref['train_days']:raise ValueError('M137 earlier cohort mismatch')
            m=fit_calibrators(tr)
            if m is None:raise ValueError('M137 earlier calibration mismatch')
            log,iso=m;x,y,w=price_samples(tr);b0=fit_band(x,y,w);base=probabilities(ta,fit(tr,8))
            pred=dict(factorized=base,raw_market=replace_probability(base,sigmoid),logistic_market=replace_probability(base,lambda z:predict_binary(log,[z])),
                      isotonic_market=replace_probability(base,lambda z:iso.predict([z])[0]),price_band=replace_probability(base,lambda z:predict_band(z,b0)))
            exact(pred,ref['results']);block=describe(pred);block['parameters']=b0.tolist();out['blocks'].setdefault(tag,{})[fee]=block
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in block['results'].items()},flush=True)
        if allpred['factorized']:
            exact(allpred,prior['continuous'][fee]['results']);out['continuous'][fee]=describe(allpred)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
