"""M81: fixed conditional market-prior anchor research."""
import argparse,json
from pathlib import Path
import numpy as np
from scipy.special import expit
from scipy.optimize import minimize
from sklearn.preprocessing import StandardScaler
from king_paired_joint import replay_pairs
from king_paired_joint_state import cohort_blocks
from king_checkpoint_replay import HORIZONS,MODES
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities,quality,diagnostic
from king_common_dynamics import paired

def fit_anchor(rows):
    xs=[];ys=[];ws=[]
    for r in rows:
        valid=[o for o in r['options'] if o['supported']]
        for o in valid:
            xs.append(o['x']);ys.append(o['won']);ws.append(1/len(valid))
    if len(ys)<40 or min(sum(ys),len(ys)-sum(ys))<10:return None
    x=np.asarray(xs);y=np.asarray(ys);w=np.asarray(ws)
    scaler=StandardScaler().fit(x,sample_weight=w);z=np.column_stack([np.ones(len(x)),scaler.transform(x)]);base=x[:,0]
    def obj(b):
        v=base+z@b
        return float(np.sum(w*(np.logaddexp(0,v)-y*v))+30*(b@b)),z.T@(w*(expit(v)-y))+60*b
    opt=minimize(obj,np.zeros(z.shape[1]),jac=True,method='L-BFGS-B')
    if not opt.success or not np.isfinite(opt.x).all():raise ValueError('Fixed conditional anchor fit failed')
    return scaler,opt.x

def predict(rows, model):
    sc,b=model
    out=[]
    for r in rows:
        o=[]
        for x in r['options']:
            z=np.r_[1.,sc.transform([x['x']])[0]]
            p=float(expit(x['x'][0]+z@b))
            o.append(dict(x,p=p))
        out.append(dict(r,options=o))
    return out

def run(root):
    blocks=cohort_blocks(root)
    out=dict(scope='Fixed conditional market anchor on reused paired historical supports; no independent holdout or actual fills.',blocks={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for k,(train,target) in blocks.items():
        m=[fit_fixed([p[i] for p in train]) for i in (0,1)];j=[fit_anchor([p[i] for p in train]) for i in (0,1)]
        o=dict(train=len(train),markets=len(target));out['blocks'][k]=o
        if any(x is None for x in j):o['qualification']='INSUFFICIENT_CONDITIONAL_STATES';continue
        a=[probabilities([p[i] for p in target],m[i]) for i in (0,1)];b=[predict(a[i],j[i]) for i in (0,1)]
        a_pair=list(zip(*a));b_pair=list(zip(*b))
        o['results']={name:{k:replay_pairs(rs,ix) for k,ix in MODES.items()} for name,rs in (('factorized',a_pair),('anchored',b_pair))}
        o['quality']={name:{str(h):quality(rs) for h,rs in zip(HORIZONS,pred)} for name,pred in (('factorized',a),('anchored',b))}
        o['diagnostic']={name:{str(h):diagnostic(rs) for h,rs in zip(HORIZONS,pred)} for name,pred in (('factorized',a),('anchored',b))}
        o['paired']={str(h):paired(x,y) for h,x,y in zip(HORIZONS,a,b)}
        print(k,len(train),len(target),{n:{z:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected')} for z,v in rs.items()} for n,rs in o['results'].items()},flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
