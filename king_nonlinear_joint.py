"""M74: fixed nonlinear acquisition-conditioned value research."""
import argparse,json
from pathlib import Path
import numpy as np
from king_pooled_joint import load_parts
from king_common_dynamics import expanded,fit,paired
from king_joint_depth import probabilities,quality,replay_joint,diagnostic

def boost(x,y,w):
    from sklearn.ensemble import HistGradientBoostingClassifier
    if len(y)<500 or min(sum(y),len(y)-sum(y))<50:raise ValueError('Insufficient boost population')
    model=HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=7,min_samples_leaf=200,l2_regularization=20.,learning_rate=.05,early_stopping=False,random_state=74)
    model.fit(np.asarray(x),np.asarray(y),sample_weight=np.asarray(w))
    if list(model.classes_)!=[0,1]:raise ValueError('Invalid class order')
    return model
def fit_boost(rows):
    x=[];y=[];w=[];cx=[];cy=[];cw=[]
    for r in rows:
        yes=[o for o in r['options'] if o['supported']]
        for o in r['options']:
            x.append(o['x']);y.append(int(o['supported']));w.append(1/len(r['options']))
        for o in yes:
            cx.append(o['x']);cy.append(o['won']);cw.append(1/len(yes))
    return (21,boost(x,y,w),boost(cx,cy,cw))
def fast_probs(rows,model):
    n,s,p=model
    if not any(r['options'] for r in rows):return [dict(r,options=[]) for r in rows]
    x=np.asarray([o['x'][:n] for r in rows for o in r['options']])
    ps=s.predict_proba(x)[:,1];pp=p.predict_proba(x)[:,1];out=[];i=0
    for r in rows:
        opts=[]
        for o in r['options']:
            opts.append(dict(o,s=float(ps[i]),p=float(pp[i])));i+=1
        out.append(dict(r,options=opts))
    return out
def run(root):
    parts,coverage=load_parts(root,row_builder=expanded);train=sorted(parts['train'],key=lambda r:r['close']);base=fit(train,21);challenger=fit_boost(train)
    out=dict(scope='Fixed nonlinear joint value on reused historical acquisition proxy; no actual fills, orders, independent holdout.',training=len(train),coverage=coverage,results={},quality={},diagnostic={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for k in ('aug1_22','aug23_30','sept','nov'):
        rows=sorted(parts[k],key=lambda r:r['close']);a,b=probabilities(rows,base),fast_probs(rows,challenger)
        out['results'][k]=dict(linear=replay_joint(a),nonlinear=replay_joint(b));out['quality'][k]=dict(linear=quality(a),nonlinear=quality(b));out['diagnostic'][k]=dict(linear=diagnostic(a),nonlinear=diagnostic(b));out['paired'][k]=paired(a,b)
        print(k,{n:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected')} for n,v in out['results'][k].items()},out['paired'][k],flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():
        raise ValueError('Use a new private external output path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
