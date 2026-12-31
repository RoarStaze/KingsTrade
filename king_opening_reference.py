"""M128 label-free causal opening-relative price reference from validated projected BTC trade arrays."""
import argparse,math,json
from datetime import datetime,timedelta,timezone
from pathlib import Path
import numpy as np
from king_hl_micro_source import load_hours
from king_explicit_micro_compare import calendar
from king_aug_explicit_compare import august_calendar,JULY_EXPLICIT_SHA
from king_quote_calibration import checked

def last_available(data,cutoff_us):
    a,b,p,_,_=data
    hi=int(np.searchsorted(b,cutoff_us,side='left'))
    lo=int(np.searchsorted(b,cutoff_us-10_000_000,side='left'))
    valid=np.flatnonzero((a[lo:hi]*1000>=cutoff_us-10_000_000)&(a[lo:hi]*1000<cutoff_us))
    if not len(valid):return None
    seq=a[lo:hi][valid];j=valid[np.flatnonzero(seq==seq.max())[-1]]
    return float(p[lo+j])

def window_mean(blocks,t):
    prices=[]
    for i in range(11,-1,-1):
        stamp=t-5*i;d=datetime.fromtimestamp(stamp,timezone.utc);h=d.replace(minute=0,second=0,microsecond=0)
        curr=blocks.get(h.strftime('%Y-%m-%d-%H'))
        if curr is None:return None
        if (d-h).total_seconds()<10:
            prev=blocks.get((h-timedelta(hours=1)).strftime('%Y-%m-%d-%H'))
            if prev is None:return None
            # Only need a small source-time slice from the prior hour, not the full block.
            cutoff=int(round(stamp*1_000_000));lo=int(np.searchsorted(prev[1],cutoff-10_000_000,side='left'))
            hi=int(np.searchsorted(curr[1],cutoff,side='left'))
            curr=tuple(np.concatenate((x[lo:],y[:hi])) for x,y in zip(prev,curr))
            order=np.argsort(curr[1],kind='stable');curr=tuple(x[order] for x in curr)
        p=last_available(curr,int(round(stamp*1_000_000)))
        if p is None:return None
        prices.append(p)
    return sum(prices)/len(prices)

def displacement(opening,current):
    if not all(math.isfinite(x) and x>0 for x in (opening,current)):raise ValueError('Invalid reference prices')
    return math.log(current/opening)

def run(manifest,sha,checkpoint):
    if checkpoint==240:
        if sha!=JULY_EXPLICIT_SHA:raise ValueError('Unexpected July source manifest')
        cal=calendar()
    elif checkpoint==480:cal=august_calendar()
    else:raise ValueError('Unexpected checkpoint')
    m=checked(manifest,sha)
    if [r['day'] for r in m['days']]!=cal:raise ValueError('Unexpected fixed calendar')
    out=dict(source_grid_manifest_sha=sha,checkpoint_seconds=checkpoint,opening_seconds=900,lag_seconds=17,window_samples=12,window_step_seconds=5,max_age_seconds=10,source_clock='block_time proxy not receipt',cover={},features={})
    for r in m['days']:
        day=datetime.fromisoformat(r['day']).replace(tzinfo=timezone.utc)
        hours=[day+timedelta(hours=i-1) for i in range(25)]
        blocks,n=load_hours(manifest.parent/r['manifest'],r['manifest_sha'],hours)
        covered=0
        for j in range(96):
            close=day.timestamp()+j*900
            opening=window_mean(blocks,close-900-17);current=window_mean(blocks,close-checkpoint-17)
            if opening is None or current is None:continue
            out['features'][close]=displacement(opening,current);covered+=1
        out['cover'][r['day']]=dict(projected_hours=len(blocks),valid_taker_rows=n,reference_closes=covered)
        print(r['day'],covered,flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-grid-manifest',required=True,type=Path);p.add_argument('--source-grid-manifest-sha256',required=True)
    p.add_argument('--checkpoint',required=True,type=int,choices=(240,480));p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private path required')
    r=run(a.source_grid_manifest,a.source_grid_manifest_sha256,a.checkpoint)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,separators=(',',':'))
if __name__=='__main__':main()
