import json,time
from datetime import datetime
from urllib.request import urlopen
from urllib.parse import urlencode

def select(candles, observed):
    eligible=[c for c in candles if 0<observed-c['end_period_ts']<=60]
    if not eligible: return None
    c=max(eligible,key=lambda c:c['end_period_ts'])
    try:
        bid=float(c['yes_bid']['close_dollars']); ask=float(c['yes_ask']['close_dollars'])
    except (KeyError,TypeError,ValueError): return None
    if not 0<bid<=ask<1: return None
    return dict(quote_ts=c['end_period_ts'],up_ask=ask,down_ask=1-bid,depth=None)

def main():
    markets=json.load(open('settlements.json'))
    items=sorted([(int(datetime.fromisoformat(m['close_time'].replace('Z','+00:00')).timestamp())-480,m['ticker']) for m in markets])
    out=[]
    for i in range(0,len(items),16):
        batch=items[i:i+16]; times=dict((ticker,t) for t,ticker in batch)
        q=urlencode(dict(market_tickers=','.join(times),start_ts=batch[0][0]-60,end_ts=batch[-1][0],period_interval=1))
        with urlopen('https://external-api.kalshi.com/trade-api/v2/markets/candlesticks?'+q,timeout=30) as response: data=json.load(response)
        for m in data['markets']:
            ticker=m['market_ticker']; observed=times[ticker]; quote=select(m['candlesticks'],observed)
            if quote: out.append(dict(ticker=ticker,observed=observed,**quote))
        time.sleep(.3)
    with open('quotes.json','w') as f: json.dump(out,f)
    print(json.dumps(dict(markets=len(items),matched=len(out),missing=len(items)-len(out),scope='Historical quote proxies; no verified fills or depth')))
    if not out: raise ValueError('No historical quotes')
if __name__=='__main__': main()
