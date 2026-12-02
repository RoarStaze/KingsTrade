"""Bounded quote requests and isolated bad-market diagnostics."""
import time
from urllib.parse import urlencode
from urllib.error import HTTPError

def batches(rows):
    batch=[]
    for r in sorted(rows,key=lambda r:r['observed']):
        if batch and (len(batch)>=16 or r['observed']-batch[0]['observed']>13500):
            yield batch; batch=[]
        batch.append(r)
    if batch: yield batch

def retrieve(batch,fetch,parse,pause=time.sleep):
    times={r['ticker']:r['observed'] for r in batch}
    if len(times)!=len(batch): raise ValueError('Duplicate request ticker')
    q=urlencode(dict(market_tickers=','.join(times),start_ts=int(min(times.values()))-120,end_ts=int(max(times.values()))+60,period_interval=1))
    try:
        pause(2)
        payload=fetch('https://external-api.kalshi.com/trade-api/v2/markets/candlesticks?'+q)
    except HTTPError as exc:
        if exc.code not in (400,404): raise
        detail=exc.read(512).decode('utf-8',errors='replace')
        print('Rejected quote request',exc.code,list(times),detail,flush=True)
        if len(batch)>1:
            cut=len(batch)//2
            a,b=retrieve(batch[:cut],fetch,parse,pause)
            c,d=retrieve(batch[cut:],fetch,parse,pause)
            return {**a,**c},{**b,**d}
        return {},{(r['ticker'],r['observed']):f'HTTP {exc.code}: {detail}' for r in batch}
    good={}; bad={}; seen=set()
    for m in payload['markets']:
        ticker=m['market_ticker']
        if ticker not in times or ticker in seen: raise ValueError('Unexpected or duplicate ticker')
        seen.add(ticker); k=(ticker,times[ticker]); w=parse(m['candlesticks'],times[ticker])
        if w is None: bad[k]='Incomplete or invalid window'
        else: good[k]=w
    for ticker,t in times.items():
        if ticker not in seen: bad[(ticker,t)]='Ticker missing in response'
    return good,bad
