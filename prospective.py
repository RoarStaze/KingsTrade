"""Prospective REST snapshot research. Public GET requests only; never submits orders."""
import argparse,json,math,time,os,subprocess,hashlib,re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote,urlencode
from decimal import Decimal
from paper import BASE,get,fee,candidate
from micro import snapshot
from prices import timestamp

VERSION='prospective-v1'
DELAYS=(1,3,5,10)
SPOT='https://data-api.binance.vision/api/v3'

def spot_book(raw):
    def levels(name):
        a=[(float(p),float(q)) for p,q in raw[name]]
        if not a or len({p for p,q in a})!=len(a) or any(not math.isfinite(p) or not math.isfinite(q) or p<=0 or q<=0 for p,q in a): raise ValueError('Invalid spot depth')
        return sorted(a,reverse=name=='bids')[:10]
    b,a=levels('bids'),levels('asks')
    if b[0][0]>=a[0][0]: raise ValueError('Crossed spot book')
    bv,av=sum(q for p,q in b),sum(q for p,q in a)
    return dict(update_id=int(raw['lastUpdateId']),bids=b,asks=a,mid=(b[0][0]+a[0][0])/2,imbalance=(bv-av)/(bv+av))

def trades_summary(raw,received):
    # Only exchange-stamped trades in the trailing ten seconds, never after receipt.
    rows=[]; seen=set()
    for r in raw:
        t=int(r['T'])/1000; i=int(r['a'])
        if not received-10<=t<=received or i in seen: continue
        p,q=float(r['p']),float(r['q'])
        if not math.isfinite(p) or not math.isfinite(q) or min(p,q)<=0 or not isinstance(r['m'],bool): raise ValueError('Invalid trade')
        seen.add(i); rows.append((t,i,p,q,-1 if r['m'] else 1))
    rows.sort()
    volume=sum(r[3] for r in rows)
    return dict(count=len(rows),imbalance=sum(r[3]*r[4] for r in rows)/volume if volume else None,volume=volume,last_trade=rows[-1][0] if rows else None,first_trade=rows[0][0] if rows else None,truncated=len(raw)>=1000,rows=rows)

def choose_sample(samples,decision,delay):
    eligible=[b for b in samples if decision+delay<=b['request']<=b['time']<=decision+delay+2.5]
    return min(eligible,key=lambda b:b['request']) if eligible else None

def depth_check(book,trade):
    # Consume opposing bids to reconstruct displayed asks, constrained by fixed limit.
    side=trade['side']; remaining=Decimal(str(trade['quantity'])); total=Decimal(0)
    if remaining<=0 or side not in ('yes','no'): raise ValueError('Invalid proposal')
    quantity=remaining; limit=Decimal(str(trade['price']))
    opposing=book['no' if side=='yes' else 'yes']
    for p,q in sorted(opposing,reverse=True):
        price=Decimal(1)-Decimal(str(p))
        if price>limit: break
        take=min(remaining,Decimal(str(q)))
        total+=take*price; remaining-=take
        if remaining<=0: break
    if remaining>0: return None
    # Maximum aggregate quadratic fee at 50 cents; split-fill rounding may exceed it.
    f=fee(int(quantity),.5)
    return dict(status='DEPTH_SUPPORTED',vwap=float(total/quantity),fee=f,cost=float(total)+f)

def signal(current,prior):
    dt=current['time']-prior['time']
    if not 5<=dt<=12: return None
    a,b=current['book'],prior['book']
    change=math.log(current['spot']['mid']/prior['spot']['mid'])*10000
    mid=a['mid']
    # Frozen exploratory heuristic; not a calibrated probability or established edge.
    delta=max(-.10,min(.10,.005*change-(mid-b['mid'])))
    p=max(.001,min(.999,mid+.25*(a['weighted_mid']-mid)+delta))
    return dict(p=p,mid=mid,btc_move_bps=change,kalshi_move=mid-b['mid'],lookback=dt,version=VERSION)

def summarize(events):
    windows={}; settlements={}
    for e in events:
        if e['event']=='window':
            if e['ticker'] in windows: raise ValueError('Duplicate observation')
            windows[e['ticker']]=e
        elif e['event']=='settlement':
            if e['ticker'] not in windows or e['ticker'] in settlements or e['result'] not in ('yes','no'): raise ValueError('Invalid settlement')
            settlements[e['ticker']]=e['result']
        else: raise ValueError('Unknown event')
    report=dict(windows=len(windows),settled=len(settlements),decisions=0,proposed=0,matched_scores=0,model_brier=None,market_brier=None,scenarios={str(d):dict(supported=0,rejected=0,missing=0,settled=0,pnl=0.) for d in DELAYS})
    scores=[]
    for ticker,e in windows.items():
        d=e.get('decision')
        if not d: continue
        report['decisions']+=1
        result=settlements.get(ticker)
        if result: scores.append(((d['p']-int(result=='yes'))**2,(d['mid']-int(result=='yes'))**2))
        t=d.get('trade')
        if not t: continue
        report['proposed']+=1
        for delay,r in report['scenarios'].items():
            c=e['checks'].get(delay)
            if c is None: r['missing']+=1
            elif c['status']=='NO_DEPTH': r['rejected']+=1
            elif c['status']=='DEPTH_SUPPORTED':
                r['supported']+=1
                if result:
                    r['settled']+=1; r['pnl']+=t['quantity']*int(t['side']==result)-c['cost']
            else: raise ValueError('Invalid check')
    report['matched_scores']=len(scores)
    if scores:
        report['model_brier']=sum(x for x,y in scores)/len(scores)
        report['market_brier']=sum(y for x,y in scores)/len(scores)
    return report

def timed(url):
    request=time.time()
    try:
        payload=get(url,timeout=1.5); received=time.time()
        if not 0<=received-request<=2: return dict(request=request,time=received,error='Slow response')
        return dict(request=request,time=received,payload=payload)
    except (OSError,ValueError,TypeError,KeyError) as exc:
        return dict(request=request,time=time.time(),error=str(exc))

def sample(pool,ticker):
    urls=[BASE+'/markets/'+quote(ticker,safe='')+'/orderbook?depth=10',
          SPOT+'/depth?symbol=BTCUSDT&limit=10',
          SPOT+'/aggTrades?symbol=BTCUSDT&limit=1000']
    a,b,c=pool.map(timed,urls)
    out=dict(time=max(a['time'],b['time'],c['time']),timing={k:{n:v for n,v in r.items() if n!='payload'} for k,r in zip(('kalshi','spot','trades'),(a,b,c))})
    for name,r,fn in [('book',a,lambda p:snapshot(p,a['request'],a['time'])),('spot',b,spot_book),('trades',c,lambda p:trades_summary(p,c['time']))]:
        try:
            if 'payload' in r: out[name]=fn(r['payload'])
        except (ValueError,TypeError,KeyError,ArithmeticError) as exc: out['timing'][name+'_parse_error']=str(exc)
    # Raw book timestamps are receipt clocks, not exchange publication timestamps.
    out['paired']=bool('book' in out and 'spot' in out and 'trades' in out and abs(a['time']-b['time'])<=1.5 and out['trades']['last_trade'] is not None and 0<=out['time']-out['trades']['last_trade']<=3)
    return out

def observe(pool,m,end):
    ticker=m['ticker']; close=timestamp(m['close_time']); target=close-480
    samples=[]; decision=None; attempted=False
    # Poll the pre-deadline window plus enough time for delayed quote checks.
    while time.time()<=min(end,target+23):
        started=time.monotonic(); s=sample(pool,ticker); samples.append(s)
        if not attempted and s['timing']['kalshi']['request']>=target:
            attempted=True
            if s['paired'] and s['time']<=target+5 and s['book']['request']>=target:
                prior=[x for x in samples[:-1] if x['paired'] and 5<=s['time']-x['time']<=12]
                if prior:
                    f=signal(s,prior[-1])
                    if f:
                        q=s['book']; quotes={'yes':(1-q['no'][0][0],math.floor(q['no'][0][1])),'no':(1-q['yes'][0][0],math.floor(q['yes'][0][1]))}
                        trade=candidate(f['p'],quotes,2000.)
                        generated=time.time()
                        if generated<=target+5:
                            decision=dict(**f,time=generated,trade=trade)
        time.sleep(max(0,2-(time.monotonic()-started)))
    checks={}
    if decision and decision['trade']:
        for d in DELAYS:
            b=choose_sample([s['book'] for s in samples if 'book' in s],decision['time'],d)
            c=depth_check(b,decision['trade']) if b else None
            checks[str(d)]=dict(c or dict(status='NO_DEPTH'),request=b['request'],time=b['time']) if b else None
    return dict(event='window',version=VERSION,ticker=ticker,target=target,close=close,time=time.time(),samples=samples,decision=decision,checks=checks)

def main(minutes,state_dir):
    state=Path(state_dir); journal=state/'prospective.jsonl'
    if not journal.exists(): raise ValueError('Missing prospective journal; refusing silent reset')
    events=[json.loads(line) for line in journal.read_text().splitlines() if line.strip()]
    summarize(events)
    def record(e):
        paths=['prospective.jsonl','PROSPECTIVE_REPORT.json']
        if e['event']=='window':
            if not re.fullmatch(r'KXBTC15M-[A-Za-z0-9-]+',e['ticker']): raise ValueError('Unsafe ticker')
            raw=e.pop('samples')
            path=Path('observations')/(e['ticker']+'.json')
            (state/path).parent.mkdir(exist_ok=True)
            payload=json.dumps(raw,allow_nan=False,separators=(',',':')).encode()
            with (state/path).open('wb') as f:
                f.write(payload); f.flush(); os.fsync(f.fileno())
            e.update(snapshot_count=len(raw),snapshot_path=str(path),snapshot_sha256=hashlib.sha256(payload).hexdigest())
            paths.append(str(path))
        with journal.open('a',encoding='utf-8') as f:
            f.write(json.dumps(e,allow_nan=False)+'\n'); f.flush(); os.fsync(f.fileno())
        events.append(e)
        report=summarize(events)
        (state/'PROSPECTIVE_REPORT.json').write_text(json.dumps(report,indent=2,allow_nan=False))
        for args in [('add',*paths),('commit','-m','Prospective '+e['event']+' '+e['ticker']),('push','origin','HEAD:refs/heads/micro-state')]:
            subprocess.run(['git','-C',str(state),*args],check=True,timeout=90)
        print(json.dumps({k:v for k,v in e.items() if k!='samples'},allow_nan=False),flush=True)
    series=get(BASE+'/series/KXBTC15M')['series']
    if series['fee_type']!='quadratic' or float(series['fee_multiplier'])!=1: raise ValueError('Fee assumption mismatch')
    seen={e['ticker'] for e in events if e['event']=='window'}
    pending={e['ticker']:e for e in events if e['event']=='window'}
    for e in events:
        if e['event']=='settlement': pending.pop(e['ticker'],None)
    end=time.time()+minutes*60
    with ThreadPoolExecutor(max_workers=3) as pool:
        while time.time()<end+900:
            now=time.time()
            for ticker,e in list(pending.items()):
                if now<e['close']: continue
                try:
                    m=get(BASE+'/markets/'+quote(ticker,safe=''))['market']
                    if m['status'] not in ('settled','finalized') or m['result'] not in ('yes','no') or not m.get('settlement_ts'): continue
                    st=timestamp(m['settlement_ts'])
                    if not e['close']<=st<=time.time(): continue
                except (OSError,ValueError,KeyError,TypeError) as exc:
                    print('Settlement unavailable',ticker,str(exc),flush=True); continue
                record(dict(event='settlement',ticker=ticker,time=time.time(),settlement_ts=st,result=m['result']))
                pending.pop(ticker)
            if time.time()>=end:
                if not pending: break
                time.sleep(10); continue
            try:
                markets=get(BASE+'/markets?'+urlencode(dict(series_ticker='KXBTC15M',status='open',limit=100)))['markets']
                eligible=[m for m in markets if m['ticker'].startswith('KXBTC15M-') and m['ticker'] not in seen and timestamp(m['close_time'])-555<=time.time()<=timestamp(m['close_time'])-480 and timestamp(m['close_time'])-457<=end]
            except (OSError,ValueError,KeyError,TypeError) as exc:
                print('Market discovery unavailable',str(exc),flush=True); time.sleep(5); continue
            if eligible:
                m=min(eligible,key=lambda m:timestamp(m['close_time']))
                e=observe(pool,m,end); record(e); seen.add(e['ticker']); pending[e['ticker']]=e
            else: time.sleep(3)
    report=summarize(events)
    Path('prospective_session.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    print(json.dumps(report,allow_nan=False),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--minutes',type=int,choices=(15,30,60,105),default=30); p.add_argument('--state-dir',required=True)
    a=p.parse_args(); main(a.minutes,a.state_dir)
