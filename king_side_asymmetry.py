"""M210: fixed YES/NO side-specific conditional calibration diagnostic."""
import argparse,json,math
from pathlib import Path
from statistics import mean
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.preprocessing import StandardScaler

from king_monotone_price import load,BLOCKS
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single
from king_paired_walkforward import ts
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized
from king_reverse_factorization import summarize
from king_conditional_price_band import conditional_scores
from king_economic_weight import errors,paired_dollars
from king_economic_anchor import fit_anchor,apply_anchor

PRIOR_SHA='eb7e0435e388345e4f2ffa81d7c175f7b041ef463884902e8c56909cb768c8c8'
NAMES=('factorized','anchor','signed_side')

def features(o):
    x=list(o['x'][:8])
    if len(x)!=8 or not all(math.isfinite(v) for v in x) or o['side'] not in ('yes','no'):
        raise ValueError('Invalid causal side feature')
    return x+[1. if o['side']=='yes' else -1.]

def fit_side(rows):
    xs=[];ys=[];weights=[]
    for r in rows:
        a=[o for o in r['options'] if o['supported']]
        for o in a:
            xs.append(features(o));ys.append(o['won']);weights.append(1/len(a))
    x=np.asarray(xs,float);y=np.asarray(ys,float);w=np.asarray(weights,float)
    if len(y)<40 or min(sum(y),len(y)-sum(y))<10 or x.shape!=(len(y),9) or len(set(x[:,8]))!=2:
        raise ValueError('Insufficient earlier side/outcome populations')
    sc=StandardScaler().fit(x[:,1:8])
    z=np.column_stack((np.ones(len(y)),sc.transform(x[:,1:8]),x[:,8]))
    def objective(b):
        v=x[:,0]+z@b
        return float(np.dot(w,np.logaddexp(0,v)-y*v)+30*(b@b)),z.T@(w*(expit(v)-y))+60*b
    result=minimize(objective,np.zeros(9),jac=True,method='L-BFGS-B')
    if not result.success or not np.isfinite(result.x).all():raise ValueError('Earlier side fit failed')
    return sc,result.x

def predict(o,m):
    x=features(o);sc,b=m
    z=np.r_[1.,sc.transform([x[1:8]])[0],x[8]]
    return float(expit(x[0]+z@b))

def apply_side(rows,m):
    return [dict(r,options=[dict(o,p=predict(o,m)) for o in r['options']]) for r in rows]

def side_residual(rows):
    out={}
    for side in ('yes','no'):
        a=[o for r in rows for o in r['options'] if o['side']==side and o['supported']]
        out[side]=dict(supported=len(a),observed=mean(o['won'] for o in a) if a else None,
                       forecast=mean(o['p'] for o in a) if a else None,
                       brier=mean((o['won']-o['p'])**2 for o in a) if a else None)
    return out

def describe(pred,ref):
    s={k:summarize(v) for k,v in pred.items()}
    for k in ('factorized','anchor'):
        if json.loads(json.dumps(s[k]['replay']))!=ref['results'][k]['replay']:
            raise ValueError('M190 exact replay mismatch')
    return dict(results=s,conditional_scores={k:conditional_scores(v) for k,v in pred.items()},
                supported_side_residual={k:side_residual(v) for k,v in pred.items()},
                dollar_errors={k:errors(v) for k,v in pred.items()},
                paired_unit=paired(pred['anchor'],pred['signed_side']),
                paired_dollar=paired_dollars(pred['anchor'],pred['signed_side']))

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M190 archive mismatch')
    out=dict(scope='Earlier-only fixed signed side conditional calibration on reused archived print-proxy outcomes; no actual fills, maker/taker inference or independent holdout.',
             prior_sha=PRIOR_SHA,archive_coverage=cov,blocks={},continuous={},no_trade=dict(trades=0,pnl=0.),
             authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        rr=[resized(p,ev[p['close']],fee) for p in rows];allpred={k:[] for k in NAMES}
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi)
            if tag not in prior['blocks'] or fee not in prior['blocks'][tag]:continue
            tr=[p for p in rr if p['options'] and eligible_single(p,a)]
            ta=[p for p in rr if a<=p['close']<b]
            base=probabilities(ta,fit(tr,8));m=fit_side(tr)
            pred=dict(factorized=base,anchor=apply_anchor(base,fit_anchor(tr,0)),signed_side=apply_side(base,m))
            block=describe(pred,prior['blocks'][tag][fee])
            block['signed_side_coefficient']=float(m[1][-1]);block['training_markets']=len(tr)
            out['blocks'].setdefault(tag,{})[fee]=block
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,block['signed_side_coefficient'],{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in block['results'].items()},flush=True)
        out['continuous'][fee]=describe(allpred,prior['continuous'][fee])
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
