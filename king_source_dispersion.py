"""M148: fixed source-only dispersion forecasts; no contract outcome access."""
import argparse,json,math
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from king_quote_calibration import checked
from king_source_sequence import BAR_SHA,CASES,load_bars,features,target,eligible_training,market_decision_day

PRIOR_SHA='b8bddcc46f0787b40d2f61dcd6c5b077933fd953e2bd04315e04e5c1a990c13e'
SIGMA_FLOOR_BPS=.1

def recent_magnitude(bars,t,h):
    v=[bars.get(t-15*i) for i in range(127,-1,-1)]
    if any(x is None or x[0] is None for x in v):return None
    r=np.diff(np.log([x[0] for x in v]))
    return float(np.std(r,ddof=1)*math.sqrt(h/15)*math.sqrt(2/math.pi))

def scale_metrics(y,p):
    if len(y)!=len(p) or not len(y):return dict(count=0,mae_bps=None,rmse_bps=None,gaussian_nll=None,coverage68=None,mean_sigma_bps=None)
    y=np.array(y,float)*1e4;p=np.array(p,float)*1e4
    if not np.isfinite(y).all() or not np.isfinite(p).all() or np.any(p<0):raise ValueError('Invalid magnitude predictions')
    sigma=np.maximum(SIGMA_FLOOR_BPS,p*math.sqrt(math.pi/2));err=p-np.abs(y)
    return dict(count=len(y),mae_bps=float(np.mean(np.abs(err))),rmse_bps=float(np.sqrt(np.mean(err*err))),
                gaussian_nll=float(np.mean(.5*math.log(2*math.pi)+np.log(sigma)+.5*(y/sigma)**2)),
                coverage68=float(np.mean(np.abs(y)<=sigma)),mean_sigma_bps=float(np.mean(sigma)))

def summarize(rows):
    return {k:scale_metrics([r['actual'] for r in rows],[r[k] for r in rows]) for k in ('ridge','mean','recent')}

def evaluate(bars,prior,h):
    anchors=[];xx=[];yy=[]
    for t in sorted(bars):
        if t%60:continue
        x=features(bars,t);y=target(bars,t,h)
        if x is None or y is None:continue
        anchors.append(t);xx.append(x);yy.append(abs(y))
    anchors=np.array(anchors,np.int64);xx=np.array(xx);yy=np.array(yy)
    if len(anchors)!=prior['training_candidates']:raise ValueError('Prior source training candidate mismatch')
    groups=defaultdict(list)
    for r in prior['matched_rows']:
        d=market_decision_day(r['close'],h)
        if r['decision_day']!=d or r['decision']!=r['close']-h:raise ValueError('Prior source time mismatch')
        groups[d].append(r)
    out=[];coverage={}
    for d,rows in sorted(groups.items()):
        v=eligible_training(anchors,h,d);nd=len(np.unique(anchors[v]//86400))
        if nd<5 or v.sum()<1000:raise ValueError('Unexpected prior qualified day')
        m=make_pipeline(StandardScaler(),Ridge(alpha=50)).fit(xx[v],yy[v]);earlier_mean=float(np.mean(yy[v]))
        keep=[];xs=[]
        for r in rows:
            t=r['decision'];x=features(bars,t);y=target(bars,t,h)
            if x is None or y!=r['actual'] or r['train']!=int(v.sum()) or r['earlier_days']!=nd:raise ValueError('Prior source forecast identity mismatch')
            mag=recent_magnitude(bars,t,h)
            if mag is None:continue
            keep.append(dict(close=r['close'],decision=t,decision_day=d,actual=y,mean=earlier_mean,recent=mag))
            xs.append(x)
        if xs:
            for r,p in zip(keep,m.predict(xs)):out.append(dict(r,ridge=max(0.,float(p))))
        coverage[datetime.fromtimestamp(d,timezone.utc).date().isoformat()]=dict(prior_matched=len(rows),matched=len(keep),train=int(v.sum()))
    a=summarize(out);r=a['ridge'];gate=bool(r['count'] and all(r['mae_bps']<a[k]['mae_bps'] and r['gaussian_nll']<a[k]['gaussian_nll'] for k in ('mean','recent')))
    daily={datetime.fromtimestamp(d,timezone.utc).date().isoformat():summarize([v for v in out if v['decision_day']==d]) for d in sorted({x['decision_day'] for x in out})}
    return dict(horizon_seconds=h,overall=a,daily=daily,coverage=coverage,source_gate=gate,matched_rows=out)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('manifest','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private report required')
    b=load_bars(a.manifest);prior=checked(a.prior_report,PRIOR_SHA)
    r=dict(scope='Historical derivative source displacement magnitude, not settlement probability or economic profit.',manifest_sha=BAR_SHA,prior_sha=PRIOR_SHA,cases={})
    for k,_,_,h in CASES:
        r['cases'][k]=evaluate(b,prior['cases'][k],h)
        print(k,r['cases'][k]['overall'],'source_gate',r['cases'][k]['source_gate'],flush=True)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
