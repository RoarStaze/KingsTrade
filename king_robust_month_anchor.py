"""M195: fixed smooth worst-month excess loss for conditional settlement."""
import argparse,json
from pathlib import Path
import numpy as np
from scipy.special import expit,logsumexp
from scipy.optimize import minimize
from sklearn.preprocessing import StandardScaler
from king_monotone_price import load,BLOCKS
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized,replay
from king_economic_weight import errors,paired_dollars,PRIOR_SHA
from king_reverse_factorization import summarize
from king_conditional_price_band import conditional_scores
from king_economic_anchor import fit_anchor,apply_anchor
from king_month_experts import completed_months,qualifies
M190_SHA='eb7e0435e388345e4f2ffa81d7c175f7b041ef463884902e8c56909cb768c8c8'
NAMES=('factorized','pooled_anchor','equal_month_anchor','robust_month_anchor')

def group_objective(b,z,y,base,w,g,beta):
    if beta not in (0.,20.):raise ValueError('Unregistered robustness objective')
    p=base+z@b
    ex=np.logaddexp(0,p)-y*p-(np.logaddexp(0,base)-y*base)
    delta=expit(p)-y;v=[];grad=[]
    for k in np.unique(g):
        ix=g==k;wk=w[ix];mass=wk.sum()
        v.append(float(np.dot(wk,ex[ix])/mass));grad.append(z[ix].T@(wk*delta[ix])/mass)
    v=np.array(v);grad=np.vstack(grad)
    if beta==0:
        value=v.mean();d=grad.mean(axis=0)
    else:
        a=beta*v;normal=logsumexp(a);value=(normal-np.log(len(v)))/beta;d=np.exp(a-normal)@grad
    mass=w.sum()
    return float(mass*value+30*(b@b)),mass*d+60*b

def fit_group(months,beta):
    x=[];y=[];w=[];g=[]
    if len(months)<3:raise ValueError('Insufficient distinct earlier groups')
    for m,k in enumerate(sorted(months)):
        for r in months[k]:
            a=[o for o in r['options'] if o['supported']]
            for o in a:
                x.append(o['x'][:8]);y.append(o['won']);w.append(1/len(a));g.append(m)
    x=np.asarray(x,float);y=np.asarray(y,float);w=np.asarray(w,float);g=np.asarray(g)
    if x.shape!=(len(y),8) or not np.isfinite(x).all() or not np.isin(y,(0,1)).all() or np.any(w<=0):raise ValueError('Invalid supported fit rows')
    sc=StandardScaler().fit(x[:,1:]);z=np.column_stack([np.ones(len(y)),sc.transform(x[:,1:])]);base=x[:,0]
    def obj(b):return group_objective(b,z,y,base,w,g,beta)
    m=minimize(obj,np.zeros(z.shape[1]),jac=True,method='L-BFGS-B')
    if not m.success or not np.isfinite(m.x).all():raise ValueError('Earlier robust offset fit failed')
    return sc,m.x

def batch_apply(rows,m):
    x=np.asarray([o['x'][:8] for r in rows for o in r['options']],float)
    if not len(x):return [dict(r,options=[]) for r in rows]
    sc,b=m;z=np.column_stack([np.ones(len(x)),sc.transform(x[:,1:])]);p=expit(x[:,0]+z@b)
    out=[];j=0
    for r in rows:
        v=r['options'];out.append(dict(r,options=[dict(o,p=float(p[j+i])) for i,o in enumerate(v)]));j+=len(v)
    if j!=len(p):raise ValueError('Unmatched robust predictions')
    return out

def describe(pred,compare="equal_month_anchor"):
    return dict(results={k:summarize(v) for k,v in pred.items()},conditional_scores={k:conditional_scores(v) for k,v in pred.items()},
                dollar_errors={k:errors(v) for k,v in pred.items()},
                paired_unit={k:paired(pred[compare],pred[k]) for k in pred if k!=compare},
                paired_dollar={k:paired_dollars(pred[compare],pred[k]) for k in pred if k!=compare})

def run(root,prior,anchor_ref):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage'] or cov!=anchor_ref['archive_coverage']:raise ValueError('Historical coverage mismatch')
    out=dict(scope='Historical earlier-month robust conditional offset; not independent holdout or actual fills.',
             archive_coverage=cov,prior_sha=PRIOR_SHA,m190_sha=M190_SHA,blocks={},continuous={},no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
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
            base=probabilities(ta,fit(tr,8));a0=apply_anchor(base,fit_anchor(tr,0))
            if json.loads(json.dumps(replay(base)))!=ref['results']['factorized']['replay'] or json.loads(json.dumps(replay(a0)))!=anchor_ref['blocks'][tag][fee]['results']['anchor']['replay']:
                raise ValueError('Exact historical control mismatch')
            pred=dict(factorized=base,pooled_anchor=a0,equal_month_anchor=batch_apply(base,fit_group(months,0.)),
                      robust_month_anchor=batch_apply(base,fit_group(months,20.)))
            block=describe(pred);block.update(info);out['blocks'].setdefault(tag,{})[fee]=block
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],block['dollar_errors'][k]['joint_dollar_mse']) for k,v in block['results'].items()},flush=True)
        if allpred['factorized']:out['continuous'][fee]=describe(allpred)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','m190-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA),checked(a.m190_report,M190_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
