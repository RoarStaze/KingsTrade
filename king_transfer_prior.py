"""M102: earlier auxiliary coefficient-prior adaptation research."""
from pathlib import Path
import argparse,json,math
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from king_transfer import auxiliary,add_horizon,fit_transfer
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts,BLOCKS
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_debit_cap import resized,replay
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities,quality,diagnostic
from king_common_dynamics import paired
from king_debit_attribution import tape,metrics

def examples(rows,cond):
    x=[];y=[];w=[]
    for r in rows:
        opts=[o for o in r['options'] if not cond or o['supported']]
        for o in opts:
            x.append(o['x'][:8]);y.append(o['won'] if cond else int(o['supported']));w.append(1/len(opts))
    if len(y)<40 or min(sum(y),len(y)-sum(y))<10:raise ValueError('Insufficient supported class population')
    return np.asarray(x),np.asarray(y),np.asarray(w)

def fit_stage(aux,target,cond):
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    ax,ay,aw=examples(aux,cond);x,y,w=examples(target,cond)
    sc=StandardScaler().fit(x,sample_weight=w)
    prior=LogisticRegression(C=.05,max_iter=1000).fit(sc.transform(ax),ay,sample_weight=aw)
    if list(prior.classes_)!=[0,1]:raise ValueError('Unexpected prior classes')
    b0=np.r_[prior.intercept_[0],prior.coef_[0]]
    z=np.column_stack([np.ones(len(x)),sc.transform(x)])
    def loss(b):
        v=z@b;delta=b-b0
        return float(np.sum(w*(np.logaddexp(0,v)-y*v))+10*(delta@delta)),z.T@(w*(expit(v)-y))+20*delta
    opt=minimize(loss,b0,jac=True,method='L-BFGS-B')
    if not opt.success or not np.isfinite(opt.x).all():raise ValueError('Target adaptation failed')
    return sc,opt.x
def predict_stage(m,x):
    sc,b=m;z=np.r_[1.,sc.transform([x[:8]])[0]]
    return float(expit(z@b))
def predict_rows(rows,models):
    return [dict(r,options=[dict(o,s=predict_stage(models[0],o['x']),p=predict_stage(models[1],o['x'])) for o in r['options']]) for r in rows]
def run(root):
    aux,coverage=auxiliary(root)
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    if {r['close'] for r in aux}&{x[1]['close'] for x in orig}:raise ValueError('Aux overlap')
    out=dict(scope='Fixed earlier auxiliary-coefficient prior on reused expanding 240 targets; no independent holdout, actual fills or orders.',auxiliary=len(aux),coverage=coverage,blocks={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for lo,hi in BLOCKS:
        t=ts(lo);tr0=[x for x in orig if eligible(x,t)];ta0=[x for x in orig if t<=x[0]['close']<ts(hi)]
        if len(tr0)<500 or days(tr0)<7 or len(ta0)<200 or days(ta0)<4:raise ValueError('Insufficient fixed cohort')
        tr=[resized(x[1],ev[x[1]['close']],'centicent') for x in tr0];tr=[x for x in tr if x['options']]
        ta=[resized(x[1],ev[x[1]['close']],'centicent') for x in ta0]
        a=probabilities(ta,fit_fixed(tr));b=probabilities([add_horizon(x,240) for x in ta],fit_transfer(aux,[add_horizon(x,240) for x in tr]))
        c=predict_rows(ta,[fit_stage(aux,tr,cond) for cond in (False,True)])
        o=dict(train=len(tr),markets=len(ta),results={},quality={},diagnostic={},concentration={},paired=dict(base_vs_prior=paired(a,c),pooled_vs_prior=paired(b,c)))
        for k,rr in (('base',a),('pooled',b),('prior',c)):
            r=replay(rr);tape_totals=metrics(tape(rr))
            if any(round(tape_totals[z],5)!=r[z] for z in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
            o['results'][k]=r;o['quality'][k]=quality(rr);o['diagnostic'][k]=diagnostic(rr);o['concentration'][k]=tape_totals
        out['blocks'][lo]=o
        print(lo,{k:{z:r[z] for z in ('intents','supported','wins','pnl','spent','drawdown','expected')} for k,r in o['results'].items()},o['concentration']['prior']['net_without_biggest_win'],flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external report path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
