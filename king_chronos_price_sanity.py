"""M123: retrospective derivative-price forecast diagnostics, not settlement or trading."""
import argparse,json,math
from pathlib import Path
from datetime import datetime,timedelta,timezone
import numpy as np
from king_quote_calibration import checked
from king_hl_micro_source import load_hours
from king_local_chronos_grid import asof
from king_explicit_micro_compare import calendar
from king_chronos_value_compare import load_forecasts
from king_chronos_naive_compare import load_naive
from structural import paired_ci

def pinball(y,q,t):
    if not all(math.isfinite(x) for x in (y,q,t)) or not 0<t<1:raise ValueError('Invalid quantile loss')
    return (t if y>=q else t-1)*(y-q)

def metrics(records,key):
    n=len(records)
    q=np.array([r[key] for r in records]);y=np.array([r['actual'] for r in records]);e=q[:,1]-y
    sig=(q[:,1]!=0)&(y!=0);m=(np.sign(q[:,1])==np.sign(y))&sig
    return dict(matched=n,mae_bp=float(np.mean(np.abs(e))),bias_bp=float(np.mean(e)),pinball_bp=float(np.mean([pinball(a,b,t) for a,row in zip(y,q) for b,t in zip(row,(.1,.5,.9))])),coverage_10_90=float(np.mean((y>=q[:,0])&(y<=q[:,2]))),direction_count=int(sig.sum()),direction_wins=int(m.sum()),direction_accuracy=float(m.sum()/sig.sum()) if sig.any() else None)

def run(source,ss,forecast,fs,naive,ns):
    s=checked(source,ss);cf,_=load_forecasts(forecast,fs,source,ss);nf=load_naive(naive,ns,source,ss)
    if [v['day'] for v in s['days']]!=calendar():raise ValueError('Unexpected dates')
    records=[];coverage={}
    for d in s['days']:
        day=datetime.fromisoformat(d['day']).replace(tzinfo=timezone.utc);hours=[day+timedelta(hours=i-1) for i in range(25)]
        blocks,_=load_hours(source.parent/d['manifest'],d['manifest_sha'],hours)
        if not blocks:coverage[d['day']]=dict(forecasts=0,matched=0);continue
        arrays=[blocks[k] for k in sorted(blocks)];a,b,p=[np.concatenate([x[i] for x in arrays]) for i in range(3)]
        order=np.argsort(b,kind='stable');a,b,p=[x[order] for x in (a,b,p)]
        num=0;matched=0
        for j in range(96):
            close=day.timestamp()+900*j
            if close not in cf or close not in nf:continue
            num+=1;end=close-270
            last=asof(a,b,p,end);prev=asof(a,b,p,end-15);actual=asof(a,b,p,close)
            if any(v is None or v<=0 for v in (last,prev,actual)):continue
            records.append(dict(observed=close,actual=math.log(actual/last)*10000,chronos=cf[close],naive=nf[close],momentum=math.log(last/prev)))
            matched+=1
        coverage[d['day']]=dict(forecasts=num,matched=matched)
    if not records:raise ValueError('No source price outcomes')
    m={k:metrics(records,k) for k in ('chronos','naive')}
    yes=[r for r in records if r['actual']!=0 and r['momentum']!=0 and r['chronos'][1]!=0]
    m['paired_direction']=dict(matched=len(yes),chronos_wins=sum((r['actual']>0)==(r['chronos'][1]>0) for r in yes),momentum_wins=sum((r['actual']>0)==(r['momentum']>0) for r in yes))
    diff=[abs(r['chronos'][1]-r['actual'])-abs(r['naive'][1]-r['actual']) for r in records]
    return dict(scope='Fixed local forecast derivative-source as-of price diagnostic; not official Kalshi settlement, actual executions, or live strategy validation.',source_grid_manifest_sha=ss,forecast_sha=fs,naive_sha=ns,coverage=coverage,metrics=m,paired_mae_difference_bp=paired_ci(records,diff),authorizes_orders=False,authorizes_promotion=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('source-grid-manifest','forecast-manifest','naive-manifest','output'):p.add_argument('--'+k,required=True,type=Path)
    for k in ('source-grid-manifest-sha256','forecast-manifest-sha256','naive-manifest-sha256'):p.add_argument('--'+k,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private report required')
    r=run(a.source_grid_manifest,a.source_grid_manifest_sha256,a.forecast_manifest,a.forecast_manifest_sha256,a.naive_manifest,a.naive_manifest_sha256)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
    print(r['metrics'],r['paired_mae_difference_bp'])
if __name__=='__main__':main()
