"""M61: independent historical BTC perpetual context, offline and research-only."""
import argparse
from collections import defaultdict
from datetime import date, timedelta
import hashlib
import json
import math
from pathlib import Path
from king_quote_calibration import (
    checked,ROWS_SHA,QUOTES_SHA,CAL,TEST,CEILING,market_windows,fit,predicted,replay,quality)

FIRST=date(2026,9,24)
LAST=date(2026,12,2)
FIELDS=('open_interest','oracle_px','mid_px')

def add_rows(ctx,records,day):
    """Accept only unique, minute-aligned BTC contexts with valid values."""
    seen=set()
    if day>=date(2026,12,3):raise ValueError('Protected context date')
    for x in records:
        tm=x['time']
        if tm.tzinfo is None:raise ValueError('Naive context clock')
        t=tm.timestamp()
        if (x['coin']!='BTC' or tm.date()!=day or t%60!=0 or t>=CEILING
            or t in seen or t in ctx):
            raise ValueError('Wrong asset, duplicate or invalid context timestamp')
        seen.add(t)
        if all(x[k] is not None and math.isfinite(x[k]) and x[k]>0 for k in FIELDS):
            ctx[t]={k:x[k] for k in FIELDS}

def context_feature(ctx,at):
    """Two-minute data lag and uninterrupted five-minute prior context."""
    t=at-120
    if not math.isfinite(t) or t%60!=0 or t>=CEILING:raise ValueError('Invalid decision time')
    if any(t-d not in ctx for d in range(0,301,60)):return None
    x=ctx[t];p=ctx[t-300]
    basis=math.log(x['mid_px']/x['oracle_px'])
    prior=math.log(p['mid_px']/p['oracle_px'])
    sign=(x['mid_px']>p['mid_px'])-(x['mid_px']<p['mid_px'])
    return [basis,basis-prior,math.log(x['open_interest']/p['open_interest'])*sign]

def load_context(manifest_path,sha):
    """Read already-downloaded private official open-data Parquet; no network path."""
    import pyarrow.parquet as pq
    path=Path(manifest_path);m=checked(path,sha);ctx={}
    if 'https://registry.opendata.aws/aws-public-blockchain/' not in m['source']:
        raise ValueError('Unexpected data source')
    expected=[(FIRST+timedelta(days=n)).isoformat() for n in range((LAST-FIRST).days+1)]
    if [r['day'] for r in m['results']]!=expected:raise ValueError('Unexpected date universe')
    for r in m['results']:
        if 'error' in r:continue
        day=date.fromisoformat(r['day'])
        if r['file']!=r['day']+'.parquet':raise ValueError('Unexpected context file name')
        p=path.parent/r['file']
        with p.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=r['sha256'] or p.stat().st_size!=r['bytes']:
                raise ValueError('Context file digest mismatch')
        records=pq.read_table(p,columns=['time','coin',*FIELDS],filters=[('coin','==','BTC')]).to_pylist()
        if len(records)!=r['btc_rows']:raise ValueError('Context row count mismatch')
        add_rows(ctx,records,day)
    return ctx

def run(rows_path,quotes_path,manifest_path,manifest_sha):
    ctx=load_context(manifest_path,manifest_sha)
    rows=checked(rows_path,ROWS_SHA);quotes=checked(quotes_path,QUOTES_SHA)
    if len(rows)!=6499 or len(quotes)!=6499 or len({r['ticker'] for r in rows})!=6499 or set(quotes)!={r['ticker'] for r in rows}:
        raise ValueError('Unexpected matched market universe')
    parts=defaultdict(list);coverage={}
    for r in sorted(rows,key=lambda r:r['observed']):
        c=r['observed']+480;s=r['settled']
        if not c<=s<CEILING:raise ValueError('Protected or invalid market time')
        p='train' if c<CAL else 'validation' if c<TEST else 'test'
        if (p=='train' and s>=CAL-900) or (p=='validation' and s>=TEST-900):continue
        a=market_windows(r,quotes[r['ticker']]);stats=coverage.setdefault(p,dict(markets=0,original_windows=0))
        stats['markets']+=1;stats['original_windows']+=len(a['obs']);new=[]
        for o in a['obs']:
            f=context_feature(ctx,o['at'])
            if f is not None:new.append(dict(o,x=o['x']+f))
        a['obs']=new;parts[p].append(a)
    if [len(parts[p]) for p in ('train','validation','test')]!=[3511,1327,1659]:
        raise ValueError('Unexpected chronological partitions')
    for p,rs in parts.items():
        coverage[p].update(matched=sum(bool(r['obs']) for r in rs),windows=sum(len(r['obs']) for r in rs),
                           matched_days=len({r['close']//86400 for r in rs if r['obs']}))
    out=dict(scope='Independent BTC perpetual context joined to reused historical targets; incomplete context coverage and unverified receipt proxy. No new independent holdout, fill or actual profit.',
             coverage=coverage,source_rows=len(ctx),manifest_sha256=manifest_sha,
             no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    if not all(coverage[p]['matched']>=n and coverage[p]['matched_days']>=10 for p,n in [('train',500),('validation',200),('test',200)]):
        return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    models={'market':None,'path':fit(parts['train'],4),'hl_leverage':fit(parts['train'],7)}
    out.update(models={k:None if v is None else [v[0].tolist(),v[1].tolist()] for k,v in models.items()},quality={},results={})
    for p in ('validation','test'):
        out['quality'][p]={k:quality(parts[p],v) for k,v in models.items()}
        out['results'][p]={k:{f'{r}:{s}':replay(parts[p],lambda o,m=v:predicted(o,m),r,s)
                              for r in (.01,.03) for s in ('best','worst')} for k,v in models.items()}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('rows','quotes','manifest','output'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--manifest-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():
        raise ValueError('Use a new private external output path')
    report=run(a.rows,a.quotes,a.manifest,a.manifest_sha256)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
