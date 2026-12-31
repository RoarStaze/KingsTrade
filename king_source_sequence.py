"""M147: prior-day source-only ridge forecast; no contract outcomes or external access."""
import argparse,json,math
from datetime import datetime,timezone
from pathlib import Path
from collections import defaultdict
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from king_quote_calibration import checked

BAR_SHA='9cd56b751ebd2a28f8cee75b8037fa42bb44176d0062317ae4f558e100462fa7'
JULY_SOURCE='d4a90791612113b543fd41765df58529f249f0db1adedc4b8ed64ff0404c3bdc'
AUG_SOURCE='6cbc40d327bc6aff763b12ba3b50ef89e7e2b8b481b1d03f7c94f6d4e0fb0606'
CASES=(('july240',7,20,270),('august480',8,22,510))

def ts(day):return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp())

def load_bars(manifest):
    d=checked(manifest,BAR_SHA);expected=[f'2026-{m:02d}-{j:02d}' for _,m,n,_ in CASES for j in range(1,n+1)]
    if [v['day'] for v in d['bars']]!=expected:raise ValueError('Unexpected bar calendar')
    out={}
    for row in d['bars']:
        day=row['day'];r=checked(manifest.parent/(day+'.json'),row['sha256'])
        source=JULY_SOURCE if day[5:7]=='07' else AUG_SOURCE
        if r['day']!=day or r['source_sha']!=source or r['source_availability']!='block_time proxy not receipt' or r['grid_seconds']!=15 or len(r['bars'])!=5760:
            raise ValueError('Unexpected bar identity')
        n=0
        for i,v in enumerate(r['bars']):
            p,s,z=v
            if p is not None and (type(p) not in (int,float) or not math.isfinite(p) or p<=0):raise ValueError('Invalid price')
            if (s is None)!=(z is None):raise ValueError('Partial flow bar')
            if s is not None and (type(s) not in (int,float) or type(z) not in (int,float) or not math.isfinite(s) or not math.isfinite(z) or abs(s)>1 or z<=0):
                raise ValueError('Invalid flow')
            n+=int(p is not None and s is not None)
            out[ts(day)+15*i]=tuple(v)
        if n!=row['usable'] or n!=r['usable']:raise ValueError('Bar coverage mismatch')
    return out

def features(bars,t):
    v=[bars.get(t-120+15*i) for i in range(9)]
    if any(x is None or x[0] is None for x in v) or any(x[1] is None or x[2] is None for x in v[1:]):return None
    p=[x[0] for x in v]
    return [math.log(b/a) for a,b in zip(p,p[1:])]+[x[1] for x in v[1:]]+[x[2] for x in v[1:]]

def target(bars,t,h):
    # Endpoints use exact grid indices; unavailable intermediate prices are excluded.
    v=[bars.get(t+i) for i in range(0,h+1,15)]
    if any(x is None or x[0] is None for x in v):return None
    return math.log(v[-1][0]/v[0][0])

def eligible_training(starts,h,day_start):
    return (starts<day_start)&(starts+h<day_start-1800)

def market_decision_day(close,h):
    return ((close-h)//86400)*86400

def metrics(y,p):
    if len(y)!=len(p) or not len(y):return dict(count=0,mae_bps=None,rmse_bps=None,direction_count=0,direction_accuracy=None)
    y,p=np.asarray(y,float),np.asarray(p,float);err=p-y
    if not np.isfinite(y).all() or not np.isfinite(p).all():raise ValueError('Invalid evaluation arrays')
    m=y!=0;pp=p[m];yy=y[m]
    return dict(count=len(y),mae_bps=float(np.mean(np.abs(err))*1e4),rmse_bps=float(np.sqrt(np.mean(err**2))*1e4),
                direction_count=int(m.sum()),direction_accuracy=float(np.mean(np.where(pp==0,.5,np.sign(pp)==np.sign(yy)))) if m.any() else None)

def summarize(rows):
    y=np.array([v['actual'] for v in rows])
    return {k:metrics(y,np.array([v[k] for v in rows])) for k in ('ridge','zero','momentum')}

def evaluate(bars,month,days,h):
    starts=[];xx=[];yy=[]
    for t in sorted(bars):
        if t%60:continue
        x=features(bars,t)
        if x is None:continue
        y=target(bars,t,h)
        if y is None:continue
        starts.append(t);xx.append(x);yy.append(y)
    starts=np.asarray(starts,dtype=np.int64);xx=np.asarray(xx,dtype=float);yy=np.asarray(yy,dtype=float)
    groups=defaultdict(list)
    for j in range(1,days+1):
        for i in range(96):
            close=ts(f'2026-{month:02d}-{j:02d}')+900*i
            groups[market_decision_day(close,h)].append(close)
    rows=[];forecast_rows=[];coverage={}
    for d,closes in sorted(groups.items()):
        valid=eligible_training(starts,h,d);nd=len(np.unique(starts[valid]//86400))
        c=dict(train=int(valid.sum()),earlier_days=nd,close_count=len(closes),forecast_count=0,matched=0,qualified=bool(nd>=5 and valid.sum()>=1000))
        coverage[datetime.fromtimestamp(d,timezone.utc).date().isoformat()]=c
        if not c['qualified']:continue
        model=make_pipeline(StandardScaler(),Ridge(alpha=50)).fit(xx[valid],yy[valid])
        t=[close-h for close in closes];xs=[features(bars,v) for v in t];idx=[i for i,x in enumerate(xs) if x is not None]
        if not idx:continue
        pred=model.predict(np.asarray([xs[i] for i in idx]))
        for i,p in zip(idx,pred):
            close=closes[i];v=t[i]
            f=dict(close=close,decision=v,decision_day=d,train=c['train'],earlier_days=nd,ridge=float(p))
            forecast_rows.append(f);c['forecast_count']+=1
            y=target(bars,v,h)
            if y is None:continue
            c['matched']+=1
            rows.append(dict(f,actual=y,zero=0.,momentum=xs[i][7]*(h//15)))
    days_report={}
    for d in sorted({r['decision_day'] for r in rows}):
        rr=[r for r in rows if r['decision_day']==d]
        days_report[datetime.fromtimestamp(d,timezone.utc).date().isoformat()]=summarize(rr)
    overall=summarize(rows);r,z=overall['ridge'],overall['zero']
    passed=bool(r['count'] and r['mae_bps']<z['mae_bps'] and r['direction_accuracy'] is not None and r['direction_accuracy']>z['direction_accuracy'])
    return dict(horizon_seconds=h,market_closes=days*96,training_candidates=len(starts),coverage=coverage,overall=overall,daily=days_report,
                forecasts=forecast_rows,matched_rows=rows,source_gate=passed)

def run(manifest):
    b=load_bars(manifest);out=dict(scope='Historical derivative price displacement, not BRTI or market settlement; no real orders or profit.',manifest_sha=BAR_SHA,cases={})
    for tag,m,n,h in CASES:
        out['cases'][tag]=evaluate(b,m,n,h)
        print(tag,out['cases'][tag]['overall'],'source_gate',out['cases'][tag]['source_gate'],flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external output required')
    r=run(a.manifest)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
