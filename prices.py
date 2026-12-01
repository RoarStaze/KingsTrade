from math import erf, sqrt, isfinite
from statistics import stdev
from datetime import datetime
import json, time
from urllib.request import urlopen
from urllib.parse import urlencode

def feature(prices, observed, strike, remaining):
    end=int(observed//60)*60
    values=[prices.get(end-i*60) for i in range(30,0,-1)]
    if any(v is None or not isfinite(v) or v<=0 for v in values) or strike<=0 or remaining<=0: return None
    sigma=stdev(b-a for a,b in zip(values,values[1:]))
    if sigma<=0: return None
    return .5*(1+erf((values[-1]-strike)/(sigma*sqrt(2*remaining/60))))

def timestamp(s):
    return datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()

def main():
    from training import evaluate
    markets=json.load(open('settlements.json'))
    start=int(min(timestamp(m['close_time']) for m in markets)//60)*60-3600
    stop=int(max(timestamp(m['close_time']) for m in markets))
    prices={}
    for t in range(start,stop,60000):
        q=urlencode(dict(symbol='BTCUSDT',interval='1m',startTime=t*1000,endTime=min(t+60000,stop)*1000-1,limit=1000))
        with urlopen('https://data-api.binance.vision/api/v3/klines?'+q,timeout=30) as response:
            for k in json.load(response): prices[int(k[0])//1000]=float(k[4])
        time.sleep(.2)
    rows=[]
    for m in markets:
        close=timestamp(m['close_time']); observed=close-480
        if not m.get('settlement_ts') or not m.get('floor_strike'): continue
        settled=timestamp(m['settlement_ts'])
        if settled<close or observed<timestamp(m['open_time']): continue
        p=feature(prices,observed,float(m['floor_strike']),480)
        if p is not None: rows.append((observed,settled,p,int(m['result']=='yes')))
    scored=evaluate(rows)
    if not scored: raise ValueError('No evaluable forecasts')
    report=dict(markets=len(markets),matched=len(rows),scored=len(scored),baseline_brier=sum(r['baseline_brier'] for r in scored)/len(scored),calibrated_brier=sum(r['brier'] for r in scored)/len(scored),accuracy=sum((r['p']>=.5)==bool(r['outcome']) for r in scored)/len(scored),source='Binance BTCUSDT proxy; no executable quotes or PnL')
    with open('forecast_report.json','w') as f: json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2))
if __name__=='__main__': main()
