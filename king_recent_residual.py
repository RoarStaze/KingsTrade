"""M60: exploratory lagged calibration residual on prior settled rounds, no live use."""
import argparse
import bisect
import math
import json
from pathlib import Path
from collections import defaultdict
from king_quote_calibration import (
    checked,ROWS_SHA,QUOTES_SHA,CAL,TEST,CEILING,market_windows,fit,predicted,replay,quality)

EMBARGO=900
LOOKBACK=14400
MIN_HISTORY=6
MAX_HISTORY=12

def history(markets):
    """Immutable lag history. Each distinct market contributes one lagged 8m quote."""
    seen=set();events=[]
    for r in markets:
        key=r['ticker'];close=r['close'];settled=r['settled']
        if key in seen or not math.isfinite(close) or not math.isfinite(settled) or not close<=settled<CEILING:
            raise ValueError('Duplicate, protected or invalid market history')
        seen.add(key)
        o=[o for o in r['obs'] if o['h']==8]
        if len(o)>1:raise ValueError('Duplicate history checkpoint')
        if not o:continue
        p=o[0]['p'];y=r['y']
        if y not in (0,1) or not 0<p<1:raise ValueError('Invalid residual history')
        events.append((settled+EMBARGO,close,key,y-p))
    events.sort()
    return tuple(e[0] for e in events),tuple(events)

def recent_feature(h,at,current_close):
    """Only earlier markets and strictly embargo-available labels; no current outcome."""
    if not math.isfinite(at) or not math.isfinite(current_close) or at>=current_close:
        raise ValueError('Invalid feature time')
    times,events=h;i=bisect.bisect_left(times,at);recent=[]
    for j in range(i-1,-1,-1):
        available,close,_,error=events[j]
        if available<=at-LOOKBACK:break
        if close>=current_close or close<at-LOOKBACK:continue
        recent.append(error)
        if len(recent)==MAX_HISTORY:break
    return sum(recent)/len(recent) if len(recent)>=MIN_HISTORY else None

def run(rows_path,quotes_path):
    rows=checked(rows_path,ROWS_SHA);quotes=checked(quotes_path,QUOTES_SHA)
    if len(rows)!=6499 or len(quotes)!=6499 or len({r['ticker'] for r in rows})!=6499 or set(quotes)!={r['ticker'] for r in rows}:
        raise ValueError('Unexpected matched market universe')
    parts=defaultdict(list)
    for r in sorted(rows,key=lambda r:r['observed']):
        close=r['observed']+480;settled=r['settled']
        if not close<=settled<CEILING:raise ValueError('Protected or invalid market time')
        part='train' if close<CAL else 'validation' if close<TEST else 'test'
        if (part=='train' and settled>=CAL-EMBARGO) or (part=='validation' and settled>=TEST-EMBARGO):continue
        parts[part].append(market_windows(r,quotes[r['ticker']]))
    if [len(parts[p]) for p in ('train','validation','test')]!=[3511,1327,1659]:
        raise ValueError('Unexpected chronological partitions')
    h=history(r for rs in parts.values() for r in rs)
    coverage={}
    for part,rs in parts.items():
        total=sum(len(r['obs']) for r in rs)
        for r in rs:
            new=[]
            for o in r['obs']:
                lag=recent_feature(h,o['at'],r['close'])
                if lag is not None:new.append(dict(o,x=o['x']+[lag]))
            r['obs']=new
        coverage[part]=dict(markets=len(rs),matched=sum(bool(r['obs']) for r in rs),
                            windows=sum(len(r['obs']) for r in rs),original_windows=total)
    # Same training observations and regularization; one fixed feature addition.
    models={'market':None,'path':fit(parts['train'],4),'recent_residual':fit(parts['train'],5)}
    out=dict(scope='Reused historical quotes and conservative settlement timestamp buffer; not verified receipt, fills, independent test or promotion.',
             coverage=coverage,models={k:None if v is None else [v[0].tolist(),v[1].tolist()] for k,v in models.items()},
             results={},quality={},no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    for p in ('validation','test'):
        out['quality'][p]={k:quality(parts[p],v) for k,v in models.items()}
        out['results'][p]={k:{f'{r}:{s}':replay(parts[p],lambda o,m=v:predicted(o,m),r,s)
                              for r in (.01,.03) for s in ('best','worst')} for k,v in models.items()}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('rows','quotes','output'):p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():
        raise ValueError('Use a new private external output path')
    result=run(a.rows,a.quotes)
    with out.open('x') as f:json.dump(result,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
