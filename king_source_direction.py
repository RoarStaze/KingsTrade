"""M154: fixed prior-only source direction classification."""
import argparse,json
from collections import defaultdict
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from king_quote_calibration import checked
from king_source_sequence import BAR_SHA,CASES,load_bars,features,target,eligible_training,market_decision_day

PRIOR_SHA='b8bddcc46f0787b40d2f61dcd6c5b077933fd953e2bd04315e04e5c1a990c13e'
NAMES=('all','returns','neutral')

def scores(y,p):
    y=np.asarray(y,float);p=np.asarray(p,float)
    if not len(y):return dict(count=0,accuracy=None,brier=None,logloss=None,mean_predicted=None,observed=None)
    if y.shape!=p.shape or np.any((y!=0)&(y!=1)) or not np.isfinite(p).all() or np.any(p<0) or np.any(p>1):raise ValueError('Invalid probability score')
    q=np.clip(p,1e-6,1-1e-6)
    return dict(count=len(y),accuracy=float(np.mean(np.where(p==.5,.5,(p>.5)==(y==1)))),brier=float(np.mean((p-y)**2)),
        logloss=float(-np.mean(y*np.log(q)+(1-y)*np.log1p(-q))),mean_predicted=float(np.mean(p)),observed=float(np.mean(y)))

def summarize(rows):
    y=[r['up'] for r in rows];out={k:scores(y,[r[k] for r in rows]) for k in NAMES}
    out['ridge_sign_accuracy']=float(np.mean([.5 if r['ridge']==0 else int((r['ridge']>0)==bool(r['up'])) for r in rows])) if rows else None
    return out

def evaluate(bars,prior,h):
    starts=[];xx=[];yy=[]
    for t in sorted(bars):
        if t%60:continue
        x=features(bars,t);y=target(bars,t,h)
        if x is None or y is None or y==0:continue
        starts.append(t);xx.append(x);yy.append(int(y>0))
    starts=np.asarray(starts,np.int64);xx=np.asarray(xx);yy=np.asarray(yy)
    groups=defaultdict(list)
    for r in prior['matched_rows']:
        if r['actual']==0:continue
        d=market_decision_day(r['close'],h)
        if d!=r['decision_day'] or r['decision']!=r['close']-h:raise ValueError('Prior timing mismatch')
        groups[d].append(r)
    rows=[];cov={}
    for d,rr in sorted(groups.items()):
        v=eligible_training(starts,h,d);n=int(v.sum());nd=len(np.unique(starts[v]//86400));up=int(yy[v].sum())
        ok=nd>=5 and n>=1000 and min(up,n-up)>=20
        key=datetime.fromtimestamp(d,timezone.utc).date().isoformat();cov[key]=dict(train=n,earlier_days=nd,up=up,target=len(rr),qualified=ok)
        if not ok:continue
        tx=[]
        for r in rr:
            t=r['decision'];x=features(bars,t);y=target(bars,t,h)
            if x is None or y!=r['actual']:raise ValueError('Prior input or target mismatch')
            tx.append(x)
        tx=np.asarray(tx);p={}
        for k,nf in [('all',24),('returns',8)]:
            m=make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=1000)).fit(xx[v,:nf],yy[v])
            p[k]=m.predict_proba(tx[:,:nf])[:,1]
        for i,r in enumerate(rr):
            rows.append(dict(close=r['close'],decision=r['decision'],decision_day=d,up=int(r['actual']>0),all=float(p['all'][i]),returns=float(p['returns'][i]),neutral=.5,ridge=r['ridge']))
    overall=summarize(rows);a=overall['all']
    gate=bool(a['count'] and a['accuracy']>.5 and all(a[k]<overall[m][k] for k in ('brier','logloss') for m in ('returns','neutral')))
    return dict(horizon_seconds=h,training_candidates=len(starts),overall=overall,coverage=cov,source_gate=gate,daily={
        datetime.fromtimestamp(d,timezone.utc).date().isoformat():summarize([r for r in rows if r['decision_day']==d]) for d in sorted({r['decision_day'] for r in rows})},matched_rows=rows)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('manifest','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private report required')
    bars=load_bars(a.manifest);prior=checked(a.prior_report,PRIOR_SHA)
    r=dict(scope='Historical derivative source direction only, not settlement or profit.',bar_sha=BAR_SHA,prior_sha=PRIOR_SHA,cases={})
    for k,_,_,h in CASES:
        r['cases'][k]=evaluate(bars,prior['cases'][k],h)
        print(k,r['cases'][k]['overall'],'source_gate',r['cases'][k]['source_gate'],flush=True)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
