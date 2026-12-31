"""M190: regularized market-prior conditional payout with economic weights."""
import argparse,json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.preprocessing import StandardScaler
from king_monotone_price import load,BLOCKS
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized,replay
from king_reverse_factorization import summarize
from king_conditional_price_band import conditional_scores
from king_economic_weight import economic_weights,errors,paired_dollars,PRIOR_SHA

NAMES={'anchor':0,'anchor_quantity':1,'anchor_quantity_squared':2}

def fit_anchor(rows,power):
    x=[];y=[];w=[];q=[]
    for r in rows:
        a=[o for o in r['options'] if o['supported']]
        for o in a:
            x.append(o['x'][:8]);y.append(o['won']);w.append(1/len(a));q.append(o['qty'])
    x=np.asarray(x,float);y=np.asarray(y,float);w=np.asarray(economic_weights(w,q,power))
    if len(y)<40 or min(y.sum(),len(y)-y.sum())<10 or x.shape!=(len(y),8) or not np.isfinite(x).all():raise ValueError('Invalid earlier anchor population')
    sc=StandardScaler().fit(x[:,1:]);z=np.column_stack([np.ones(len(y)),sc.transform(x[:,1:])]);base=x[:,0]
    def obj(b):
        v=base+z@b
        return float(np.dot(w,np.logaddexp(0,v)-y*v)+30*(b@b)),z.T@(w*(expit(v)-y))+60*b
    m=minimize(obj,np.zeros(z.shape[1]),jac=True,method='L-BFGS-B')
    if not m.success or not np.isfinite(m.x).all():raise ValueError('Earlier anchor fit failed')
    return sc,m.x

def predict_anchor(x,m):
    sc,b=m;x=np.asarray(x,float)
    if x.shape!=(8,) or not np.isfinite(x).all():raise ValueError('Invalid causal anchor features')
    z=np.r_[1.,sc.transform([x[1:]])[0]]
    return float(expit(x[0]+z@b))

def apply_anchor(rows,m):
    return [dict(r,options=[dict(o,p=predict_anchor(o['x'][:8],m)) for o in r['options']]) for r in rows]

def describe(pred,reference):
    if json.loads(json.dumps(replay(pred['factorized'])))!=reference['results']['factorized']['replay']:
        raise ValueError('M137 exact comparator mismatch')
    return dict(results={k:summarize(v) for k,v in pred.items()},conditional_scores={k:conditional_scores(v) for k,v in pred.items()},
                dollar_errors={k:errors(v) for k,v in pred.items()},
                paired_unit={k:paired(pred['anchor'],pred[k]) for k in pred if k!='anchor'},
                paired_dollar={k:paired_dollars(pred['anchor'],pred[k]) for k in pred if k!='anchor'})

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M137 archive coverage mismatch')
    out=dict(scope='Historical fixed market-prior residual plus economic training weights, no independent holdout or actual fills.',
             archive_coverage=cov,prior_sha=PRIOR_SHA,blocks={},continuous={},no_trade=dict(trades=0,pnl=0.),
             authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in rows];allpred={k:[] for k in ('factorized',*NAMES)}
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b];ref=prior['blocks'][tag][fee]
            if 'qualification' in ref:continue
            if len(tr)!=ref['train'] or len(ta)!=ref['evaluation_markets'] or count_days(tr)!=ref['train_days']:raise ValueError('M137 cohort mismatch')
            base=probabilities(ta,fit(tr,8));pred={'factorized':base}
            for k,power in NAMES.items():pred[k]=apply_anchor(base,fit_anchor(tr,power))
            block=describe(pred,ref);out['blocks'].setdefault(tag,{})[fee]=block
            for k in pred:allpred[k].extend(pred[k])
            print(tag,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],block['dollar_errors'][k]['joint_dollar_mse']) for k,v in block['results'].items()},flush=True)
        if allpred['factorized']:out['continuous'][fee]=describe(allpred,prior['continuous'][fee])
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
