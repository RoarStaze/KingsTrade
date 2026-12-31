"""M150: fixed empirical standardized source displacement distribution."""
import argparse,json,math,hashlib
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
from scipy.special import ndtr
from scipy.stats import t as student_t
from king_quote_calibration import checked
from king_source_sequence import BAR_SHA,CASES,load_bars,target,eligible_training,market_decision_day
from king_source_dispersion import recent_magnitude,SIGMA_FLOOR_BPS

PRIOR_SHA='1d02b38adbf04e0e300fa8d26aa42795b671ddaae620c1e1d6d87806abdaf020'
THRESHOLDS=np.array([-2.,-1.,-.5,0.,.5,1.,2.])
NAMES=('empirical','gaussian','student5')

def empirical(sorted_samples,threshold):
    return (np.searchsorted(sorted_samples,threshold,side='right')+1)/(len(sorted_samples)+2)

def scale(magnitude):
    if magnitude is None:return None
    return max(SIGMA_FLOOR_BPS/1e4,magnitude*math.sqrt(math.pi/2))

def threshold_scores(y,p):
    y=np.asarray(y,float);p=np.asarray(p,float)
    if len(y)==0:return dict(count=0,brier=None,logloss=None,observed=[],predicted=[])
    if p.shape!=(len(y),len(THRESHOLDS)) or not np.isfinite(y).all() or not np.isfinite(p).all() or np.any(p<0) or np.any(p>1):raise ValueError('Invalid distribution evaluation')
    actual=y[:,None]<=THRESHOLDS[None,:];q=np.clip(p,1e-6,1-1e-6)
    return dict(count=len(y),brier=float(np.mean((actual-p)**2)),logloss=float(-np.mean(actual*np.log(q)+(1-actual)*np.log1p(-q))),
                observed=np.mean(actual,axis=0).tolist(),predicted=np.mean(p,axis=0).tolist())

def source_samples(bars,h):
    starts=[];z=[]
    for t in sorted(bars):
        if t%60:continue
        y=target(bars,t,h)
        if y is None:continue
        mag=recent_magnitude(bars,t,h)
        if mag is None:continue
        starts.append(t);z.append(y/scale(mag))
    return np.array(starts,dtype=np.int64),np.array(z,float)

def distribution(starts,z,d,h):
    m=eligible_training(starts,h,d);nd=len(np.unique(starts[m]//86400))
    return (np.sort(z[m]),int(m.sum()),nd) if nd>=5 and m.sum()>=1000 else (None,int(m.sum()),nd)

def summarize(rows):
    y=[r['z'] for r in rows]
    return {k:threshold_scores(y,[r[k] for r in rows]) for k in NAMES}

def evaluate(bars,prior,h):
    starts,z=source_samples(bars,h);groups=defaultdict(list)
    for r in prior['matched_rows']:
        d=market_decision_day(r['close'],h)
        if r['decision_day']!=d or r['decision']!=r['close']-h:raise ValueError('Prior timing mismatch')
        groups[d].append(r)
    g=ndtr(THRESHOLDS).tolist();s=student_t.cdf(THRESHOLDS/math.sqrt(3/5),df=5).tolist()
    rows=[];cov={}
    for d,rr in sorted(groups.items()):
        a,n,nd=distribution(starts,z,d,h)
        key=datetime.fromtimestamp(d,timezone.utc).date().isoformat()
        c=dict(train=n,earlier_days=nd,matched=len(rr),qualified=a is not None,scored=0);cov[key]=c
        if a is None:continue
        c['sorted_sha']=hashlib.sha256(a.astype('<f8').tobytes()).hexdigest()
        e=empirical(a,THRESHOLDS).tolist()
        for r in rr:
            t=r['decision'];y=target(bars,t,h);m=recent_magnitude(bars,t,h)
            if y!=r['actual'] or m!=r['recent']:raise ValueError('Prior source magnitude mismatch')
            rows.append(dict(close=r['close'],decision=t,decision_day=d,z=float(y/scale(m)),empirical=e,gaussian=g,student5=s))
            c['scored']+=1
    overall=summarize(rows);a=overall['empirical']
    gate=bool(a['count'] and all(a[k]<overall[m][k] for k in ('brier','logloss') for m in ('gaussian','student5')))
    daily={datetime.fromtimestamp(d,timezone.utc).date().isoformat():summarize([r for r in rows if r['decision_day']==d]) for d in sorted({r['decision_day'] for r in rows})}
    return dict(horizon_seconds=h,training_candidates=len(starts),overall=overall,source_gate=gate,coverage=cov,daily=daily,matched_rows=rows)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('manifest','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    bars=load_bars(a.manifest);prior=checked(a.prior_report,PRIOR_SHA)
    r=dict(scope='Historical source standardized displacement distribution; not BRTI, settlement or economic profit.',bar_sha=BAR_SHA,prior_sha=PRIOR_SHA,thresholds=THRESHOLDS.tolist(),cases={})
    for k,_,_,h in CASES:
        r['cases'][k]=evaluate(bars,prior['cases'][k],h)
        print(k,r['cases'][k]['overall'],'source_gate',r['cases'][k]['source_gate'],flush=True)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
