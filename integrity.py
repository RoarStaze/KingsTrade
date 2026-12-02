"""Historical timing audit. Candle proxies are not executable order books."""
import json,math,hashlib,time
from collections import Counter
from urllib.parse import urlencode
from paper import candidate, settle
from residual import EXPECTED_MODEL, score
from quotes import fetch_json
from prices import timestamp
from ml import vector

def window(candles,target):
    wanted={target-60:'early',target:'target',target+60:'next'}
    out={}; seen=set()
    for c in candles:
        t=c['end_period_ts']
        if t not in wanted: continue
        if t in seen: raise ValueError('Duplicate candle timestamp')
        seen.add(t)
        try:
            b=float(c['yes_bid']['close_dollars']); a=float(c['yes_ask']['close_dollars'])
            if not 0<b<=a<1: return None
            v=dict(ts=t,yes=a,no=round(1-b,4))
            if t==target+60:
                lo=float(c['yes_bid']['low_dollars']); hi=float(c['yes_ask']['high_dollars'])
                if not 0<=lo<=b<=a<=hi<=1: return None
                v.update(yes_worst=hi,no_worst=round(1-lo,4))
            out[wanted[t]]=v
        except (KeyError,TypeError,ValueError): return None
    return out if len(out)==3 else None

def aligned_prices(data,asof):
    return {t:v for t,(v,end_ms) in data.items() if end_ms<asof*1000 and t+60<=asof}

def execution(t,next_candle,p,balance):
    # Ex-ante fixed limit, same side and quantity; future candle only screens hypothetical fill.
    if t is None or t['cost']>balance or next_candle[t['side']+'_worst']>t['price']+1e-9: return None
    return t

def replay(rows,mode,slip):
    balance=peak=2000.; fees=dd=adverse=expected=0.; trades=wins=proposed=0; available=-math.inf
    for r in sorted(rows,key=lambda r:r['observed']):
        early=mode.startswith('early')
        decision=r['observed']-60 if early else r['observed']
        if decision<=available: continue
        q=r['early'] if early or mode=='legacy' else r['target']
        p=r['p_early'] if early else r['p']
        t=candidate(p,{s:(q[s]+slip-.01,10) for s in ('yes','no')},balance)
        if t is None: continue
        proposed+=1
        if mode=='target_limit':
            adverse+=max(0,r['next'][t['side']+'_worst']-t['price'])
            t=execution(t,r['next'],p,balance)
            if t is None: continue
        result='yes' if r['outcome'] else 'no'
        balance+=settle(t,result); trades+=1; wins+=int(t['side']==result); fees+=t['fee']; expected+=t['quantity']*t['edge']; available=r['settled']
        peak=max(peak,balance); dd=max(dd,1-balance/peak)
    return dict(pnl=balance-2000,proposed=proposed,trades=trades,wins=wins,fees=fees,expected=expected,drawdown=dd,proxy_fill_rate=trades/proposed if proposed else None,mean_adverse_excess=adverse/proposed if proposed and mode=='target_limit' else None)

def probabilities(models,features):
    import numpy as np
    x=np.array(features); ps=[]
    for model,cal in models:
        p=np.clip(model.predict_proba(x)[:,1],1e-6,1-1e-6)
        ps.append(cal.predict_proba(np.log(p/(1-p)).reshape(-1,1))[:,1])
    return np.mean(ps,axis=0).tolist()

def evaluate(rows):
    if not rows: return None
    def midpoint(q): return (q['yes']+1-q['no'])/2
    return dict(markets=len(rows),start=rows[0]['observed'],end=rows[-1]['observed'],metrics={'frozen_at_target':score(rows,[r['p'] for r in rows]),'frozen_one_minute_early':score(rows,[r['p_early'] for r in rows]),'market_early':score(rows,[midpoint(r['early']) for r in rows]),'market_target':score(rows,[midpoint(r['target']) for r in rows])},mean_abs_midpoint_move=sum(abs(midpoint(r['target'])-midpoint(r['early'])) for r in rows)/len(rows),replay={mode:{str(s):replay(rows,mode,s) for s in (.01,.03,.05,.10)} for mode in ('legacy','early_aligned','target_aligned','target_limit')})

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen model digest mismatch')
    frozen=joblib.load('frozen_model.joblib')
    old={(q['ticker'],q['observed']):q for q in json.load(open('quotes.json'))}
    old_end=max(t for _,t in old)
    markets=[]; seen=set()
    for m in json.load(open('settlements.json')):
        if m.get('strike_type') not in ('greater','greater_or_equal') or not m.get('floor_strike') or not m.get('settlement_ts') or m['result'] not in ('yes','no'): continue
        t=timestamp(m['close_time'])-480; settled=timestamp(m['settlement_ts'])
        if t-60<=frozen['training_cutoff'] or t-60<timestamp(m['open_time']) or settled<t+480: continue
        if m['ticker'] in seen: raise ValueError('Duplicate market')
        seen.add(m['ticker']); markets.append(dict(ticker=m['ticker'],observed=t,settled=settled,strike=float(m['floor_strike']),outcome=int(m['result']=='yes')))
    markets.sort(key=lambda r:r['observed'])
    if len(markets)<100: raise ValueError('Insufficient eligible markets')
    windows={}; missing=Counter()
    for i in range(0,len(markets),16):
        batch=markets[i:i+16]; times={r['ticker']:r['observed'] for r in batch}
        query=urlencode(dict(market_tickers=','.join(times),start_ts=int(batch[0]['observed'])-120,end_ts=int(batch[-1]['observed'])+60,period_interval=1))
        payload=fetch_json('https://external-api.kalshi.com/trade-api/v2/markets/candlesticks?'+query)
        for m in payload['markets']:
            ticker=m['market_ticker']
            if ticker not in times or ticker in windows: raise ValueError('Unexpected or duplicate response ticker')
            w=window(m['candlesticks'],times[ticker])
            if w is not None: windows[ticker]=w
        if i%160==0: print('Quote window progress',i,len(markets),len(windows),flush=True)
        time.sleep(2)
    start=int(markets[0]['observed']//60)*60-3600; stop=int(markets[-1]['observed']); data={}
    for t in range(start,stop,60000):
        query=urlencode(dict(symbol='BTCUSDT',interval='1m',startTime=t*1000,endTime=min(t+60000,stop)*1000-1,limit=1000))
        for k in fetch_json('https://data-api.binance.vision/api/v3/klines?'+query):
            if int(k[0])%60000==0 and int(k[6])==int(k[0])+59999: data[int(k[0])//1000]=(float(k[4]),int(k[6]))
        time.sleep(.2)
    rows=[]; early=[]; current=[]
    for r in markets:
        w=windows.get(r['ticker'])
        if not w: missing['quote_window']+=1; continue
        t=r['observed']
        # Extract only the needed 30 closed minutes for each forecast, avoiding future prices.
        a=aligned_prices({i:data[i] for i in range(int(t)-1860,int(t),60) if i in data},t-60)
        b=aligned_prices({i:data[i] for i in range(int(t)-1800,int(t),60) if i in data},t)
        xe=vector(a,t-60,r['strike']); xt=vector(b,t,r['strike'])
        if xe is None or xt is None: missing['btc_features']+=1; continue
        key=(r['ticker'],t); prior=old.get(key)
        archive_match=bool(prior and prior['quote_ts']==w['early']['ts'] and abs(prior['up_ask']-w['early']['yes'])<1e-8 and abs(prior['down_ask']-w['early']['no'])<1e-8)
        rows.append(dict(r,**w,archive_match=archive_match)); early.append(xe); current.append(xt)
    if len(rows)<100: raise ValueError('Insufficient complete paired windows')
    for r,p,pe in zip(rows,probabilities(frozen['models'],current),probabilities(frozen['models'],early)): r.update(p=p,p_early=pe)
    archived=[r for r in rows if r['archive_match']]; new=[r for r in rows if r['observed']>old_end]
    report=dict(scope='Exploratory historical candle proxies, assumed ten-contract depth, no verified fills; aligned early forecast uses frozen eight-minute model at nine minutes as sensitivity',eligible=len(markets),complete=len(rows),excluded=dict(missing),archive_exact_matches=len(archived),archive_unmatched_old=sum(r['observed']<=old_end and not r['archive_match'] for r in rows),new_after_archive=len(new),archive_end=old_end,all=evaluate(rows),archive=evaluate(archived),extension=evaluate(new))
    with open('integrity_report.json','w') as f: json.dump(report,f,indent=2,allow_nan=False)
    with open('integrity_rows.json','w') as f: json.dump(rows,f,allow_nan=False)
    print(json.dumps(report,allow_nan=False))

if __name__=='__main__': main()
