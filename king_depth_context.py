"""M62: offline, timestamp-aligned independent BTC order-book pressure research."""
import argparse
import bisect
from collections import defaultdict
from datetime import datetime,timedelta,timezone
import hashlib
import json
import math
from statistics import mean
from structural import paired_ci
from paper import fee
from pathlib import Path
from king_quote_calibration import (
    checked,ROWS_SHA,QUOTES_SHA,CAL,TEST,CEILING,market_windows,fit,predicted,replay,quality)

BLOCKS=(('2026-09-25','2026-10-07'),('2026-11-01','2026-11-08'),('2026-11-15','2026-11-22'))
EARLIER_BLOCKS=(('2026-09-25','2026-10-07'),('2026-10-07','2026-10-14'),('2026-10-14','2026-10-21'))
REPLICATION_BLOCKS=(('2026-10-21','2026-11-01'),)
AUGUST_BLOCKS=(('2026-08-01','2026-08-31'),)
JULY_PAIRED_BLOCKS=(('2026-07-01','2026-07-21'),)
LAG=62
MAX_AGE=30

def stamp(s):
    t=datetime.fromisoformat(s)
    # Archive capture clock is UTC, checked against the hourly partition and event time.
    return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t.astimezone(timezone.utc)

def parse_snapshot(x,hour,seen=None):
    z=x['raw']['data'];t=stamp(x['time']).timestamp();e=z['time']/1000
    if (x['raw']['channel']!='l2Book' or z['coin']!='BTC' or not hour.timestamp()<=t<(hour+timedelta(hours=1)).timestamp()
        or t>=CEILING or not 0<=t-e<=MAX_AGE or (seen is not None and t in seen)):
        raise ValueError('Invalid asset or book clock')
    if seen is not None:seen.add(t)
    b,a=z['levels']
    if len(b)<20 or len(a)<20:raise ValueError('Partial book')
    b=[(float(v['px']),float(v['sz'])) for v in b[:20]];a=[(float(v['px']),float(v['sz'])) for v in a[:20]]
    if (any(not math.isfinite(p) or not math.isfinite(s) or p<=0 or s<=0 for p,s in b+a) or b[0][0]>=a[0][0]
        or any(b[i][0]<=b[i+1][0] or a[i][0]>=a[i+1][0] for i in range(19))):
        raise ValueError('Invalid book levels')
    def imb(n):
        bv=sum(s for _,s in b[:n]);av=sum(s for _,s in a[:n]);return (bv-av)/(bv+av)
    return (t,e,imb(1),imb(5),imb(20))

def book_index(rows):
    rs=sorted(rows);times=[]
    for r in rs:
        if len(r)!=5 or not all(math.isfinite(v) for v in r) or r[0]>=CEILING or not 0<=r[0]-r[1]<=MAX_AGE or any(abs(x)>1 for x in r[2:]):
            raise ValueError('Invalid depth observation')
        if times and r[0]==times[-1]:raise ValueError('Duplicate book receipt')
        times.append(r[0])
    return times,rs

def book_feature(index,at):
    """Both event and capture times are strictly earlier than the quote cutoff."""
    if not math.isfinite(at) or at%60!=0 or at>=CEILING:raise ValueError('Invalid decision time')
    times,rs=index
    def at_cutoff(c):
        i=bisect.bisect_left(times,c)-1
        if i<0 or c-rs[i][1]>MAX_AGE:return None
        return rs[i]
    a=at_cutoff(at-LAG);b=at_cutoff(at-LAG-60)
    if a is None or b is None:return None
    return [a[2],a[3],a[4],a[3]-b[3]]

def paired_brier(rs,baseline,challenger):
    observations=[];diff=[]
    for r in rs:
        if not r['obs']:continue
        y=r['y'];observations.append(dict(observed=r['close']))
        diff.append(mean((challenger(o)-y)**2-(baseline(o)-y)**2 for o in r['obs']))
    if not diff:return None
    days=len({int(r['observed']//86400) for r in observations})
    return paired_ci(observations,diff) if days>=5 else dict(mean=mean(diff),low=None,high=None,days=days)

def positive_diagnostic(rs,predict):
    # Fixed descriptive zero-edge screen, not the strategy's 5pp entry gate.
    records=[]
    for r in rs:
        for o in r['obs']:
            prob=predict(o)
            if not math.isfinite(prob) or not 0<=prob<=1:raise ValueError('Invalid probability')
            options=[]
            for side,p,ask in (('yes',prob,o['ask']),('no',1-prob,o['no'])):
                price=round(ask+.01,4)
                if not 0<price<1:continue
                cost=price+fee(10,price)/10
                if p>cost:options.append((p-cost,side,p,price,cost))
            if not options:continue
            edge,side,p,price,cost=max(options);won=int((side=='yes')==bool(r['y']))
            f=o['future']
            records.append(dict(observed=o['at'],edge=edge,won=won,net=won-cost,
                best=None if f is None else f['best_'+side]<=price+1e-9,
                worst=None if f is None else f['worst_'+side]<=price+1e-9))
            break
    def summarize(group):
        days=len({int(x['observed']//86400) for x in group})
        return dict(n=len(group),wins=sum(x['won'] for x in group),
            mean_estimated_edge=mean(x['edge'] for x in group) if group else None,
            net_per_unit=mean(x['net'] for x in group) if group else None,days=days,
            interval=paired_ci(group,[x['net'] for x in group]) if days>=5 else None)
    return dict(all=summarize(records),best=summarize([r for r in records if r['best'] is True]),
        worst=summarize([r for r in records if r['worst'] is True]),missing=sum(r['best'] is None for r in records))

def expected_hours(blocks=BLOCKS):
    if blocks not in (BLOCKS,EARLIER_BLOCKS,REPLICATION_BLOCKS,AUGUST_BLOCKS,JULY_PAIRED_BLOCKS):raise ValueError('Unknown fixed calendar')
    out=[]
    for a,b in blocks:
        h=stamp(a)-timedelta(hours=1);end=stamp(b)
        while h<end:out.append(h.isoformat());h+=timedelta(hours=1)
    return list(dict.fromkeys(out))

def partition(close,settled,blocks=BLOCKS):
    if not close<=settled<CEILING:raise ValueError("Protected or invalid market time")
    p=next((p for (a,b),p in zip(blocks,("train","validation","test")) if stamp(a).timestamp()<=close<stamp(b).timestamp()),None)
    cal,test=(CAL,TEST) if blocks==BLOCKS else (stamp(blocks[1][0]).timestamp(),stamp(blocks[2][0]).timestamp())
    if (p=="train" and settled>=cal-900) or (p=="validation" and settled>=test-900):return None
    return p

def load_books(manifest_path,sha,blocks=BLOCKS):
    """Verify manifest and reproduce all derived book pressure rows from local LZ4 files."""
    import lz4.frame
    p=Path(manifest_path);m=checked(p,sha);rows=[]
    if 'https://registry.opendata.aws/aws-public-blockchain/' not in m['source'] or m['blocks']!=[list(x) for x in blocks]:
        raise ValueError('Unexpected archive source or blocks')
    if [r['hour'] for r in m['results']]!=expected_hours(blocks):raise ValueError('Unexpected hourly archive universe')
    for r in m['results']:
        if 'error' in r:continue
        h=stamp(r['hour']);name=h.strftime('%Y%m%d-%H')+'.lz4'
        if r['file']!=name:raise ValueError('Unexpected raw file name')
        raw=(p.parent/name).read_bytes()
        if len(raw)!=r['bytes'] or hashlib.sha256(raw).hexdigest()!=r['sha256']:
            raise ValueError('Book file digest mismatch')
        seen=set();ss=[];invalid=0
        for line in lz4.frame.decompress(raw).splitlines():
            try:ss.append(parse_snapshot(json.loads(line),h,seen))
            except (ValueError,TypeError,KeyError,IndexError,OverflowError):invalid+=1
        ss.sort()
        if len(ss)!=r['snapshots'] or invalid!=r['invalid'] or ss!=[tuple(x) for x in r['rows']]:
            raise ValueError('Book derivation mismatch')
        rows.extend(ss)
    return book_index(rows)

def run(rows_path,quotes_path,manifest_path,sha,blocks=BLOCKS):
    if blocks not in (BLOCKS,EARLIER_BLOCKS):raise ValueError('Replication calendar is not a fitting calendar')
    ix=load_books(manifest_path,sha,blocks)
    rows=checked(rows_path,ROWS_SHA);quotes=checked(quotes_path,QUOTES_SHA)
    if len(rows)!=6499 or len(quotes)!=6499 or len({r['ticker'] for r in rows})!=6499 or set(quotes)!={r['ticker'] for r in rows}:
        raise ValueError('Unexpected matched market universe')
    parts=defaultdict(list);coverage={}
    for r in sorted(rows,key=lambda r:r['observed']):
        c=r['observed']+480;s=r['settled']
        p=partition(c,s,blocks)
        if p is None:continue
        a=market_windows(r,quotes[r['ticker']]);stats=coverage.setdefault(p,dict(markets=0,original_windows=0))
        stats['markets']+=1;stats['original_windows']+=len(a['obs']);new=[]
        for o in a['obs']:
            f=book_feature(ix,o['at'])
            if f is not None:new.append(dict(o,x=o['x']+f))
        a['obs']=new;parts[p].append(a)
    for p,rs in parts.items():
        coverage[p].update(matched=sum(bool(r['obs']) for r in rs),windows=sum(len(r['obs']) for r in rs),
                           matched_days=len({r['close']//86400 for r in rs if r['obs']}))
    out=dict(scope='New independent book covariates, reused historical targets; indicative lagged quote/candle support, not actual fills or independent outcome holdout.',
             coverage=coverage,source_snapshots=len(ix[0]),manifest_sha256=sha,calendar=[list(b) for b in blocks],
             no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    if not all(coverage.get(p,{}).get('matched',0)>=n and coverage[p]['matched_days']>=5 for p,n in [('train',500),('validation',200),('test',200)]):
        return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    models={'market':None,'path':fit(parts['train'],4),'book_pressure':fit(parts['train'],8)}
    out.update(models={k:None if v is None else [v[0].tolist(),v[1].tolist()] for k,v in models.items()},quality={},results={},paired_brier={},positive_edge_diagnostic={})
    for p in ('validation','test'):
        out['quality'][p]={k:quality(parts[p],v) for k,v in models.items()}
        out['paired_brier'][p]=paired_brier(parts[p],lambda o:predicted(o,models['path']),lambda o:predicted(o,models['book_pressure']))
        out['positive_edge_diagnostic'][p]={k:positive_diagnostic(parts[p],lambda o,m=v:predicted(o,m)) for k,v in models.items()}
        out['results'][p]={k:{f'{r}:{s}':replay(parts[p],lambda o,m=v:predicted(o,m),r,s)
                              for r in (.01,.03) for s in ('best','worst')} for k,v in models.items()}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('rows','quotes','manifest','output'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--manifest-sha256',required=True)
    p.add_argument('--earlier-coverage-study',action='store_true')
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.rows,a.quotes,a.manifest,a.manifest_sha256,EARLIER_BLOCKS if a.earlier_coverage_study else BLOCKS)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
