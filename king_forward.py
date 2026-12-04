"""M44: frozen prospective public-data experiment. No order endpoints or credentials."""
import argparse,gzip,hashlib,json,math,os,re,subprocess,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote,urlencode
from paper import BASE,get,fee
from micro import snapshot
from prospective import spot_book
from prices import timestamp

VERSION='forward-v1'
PILOT=20
HOLDOUT=1000
MODES=('market','binance','usd')
DELAYS=(1,3,5,10)
PERIOD=2.
MIN_EDGE=.05
RESERVE=.01
BRANCH='forward-state'
# M43 workflow completed after this instant. Only entire future market windows.
AFTER=timestamp('2026-12-04T06:31:11Z')
SOURCES=('kalshi','coinbase','bitstamp','binance')

def usd_book(raw,received=None):
    def levels(name):
        a=[(float(v[0]),float(v[1])) for v in raw[name]]
        if not a or len({p for p,q in a})!=len(a) or any(not math.isfinite(p) or not math.isfinite(q) or min(p,q)<=0 for p,q in a):
            raise ValueError('Invalid USD levels')
        return sorted(a,reverse=name=='bids')[:10]
    b,a=levels('bids'),levels('asks')
    if b[0][0]>=a[0][0]: raise ValueError('Crossed USD book')
    stamp=None
    if raw.get('microtimestamp') is not None: stamp=int(raw['microtimestamp'])/1e6
    elif raw.get('time') is not None: stamp=timestamp(raw['time'])
    elif raw.get('timestamp') is not None: stamp=float(raw['timestamp'])
    if stamp is not None and (not math.isfinite(stamp) or (received is not None and not -.5<=received-stamp<=3)):
        raise ValueError('Stale or future exchange timestamp')
    return dict(bids=b,asks=a,mid=(b[0][0]+a[0][0])/2,exchange_time=stamp,sequence=raw.get('sequence'))

def paired(timings):
    if not timings or any('error' in v or not 0<=v['time']-v['request']<=1.5 for v in timings): return False
    return max(v['time'] for v in timings)-min(v['request'] for v in timings)<=1.5 and max(v['time'] for v in timings)-min(v['time'] for v in timings)<=.75

def signal(cur,prior,mode):
    if mode not in MODES: raise ValueError('Unknown mode')
    if not cur.get('paired') or not prior.get('paired') or not 5<=cur['time']-prior['time']<=12: return None
    b=cur['book']; m=b['mid']; old=prior['book']['mid']
    if mode=='market': return m
    if mode=='binance':
        move=math.log(cur['binance']['mid']/prior['binance']['mid'])*10000
    else:
        moves=[math.log(cur[k]['mid']/prior[k]['mid'])*10000 for k in ('coinbase','bitstamp')]
        # Disagreement abstains from directional adjustment. No inferred BRTI.
        if moves[0]*moves[1]<=0: return m
        move=math.copysign(min(map(abs,moves)),moves[0])
    d=max(-.10,min(.10,.005*move-(m-old)))
    return max(.001,min(.999,m+.25*(b['weighted_mid']-m)+d))

def depth_cost(book,side,n,limit):
    from decimal import Decimal
    if side not in ('yes','no') or not isinstance(n,int) or n<1 or not 0<limit<1: raise ValueError('Invalid depth request')
    remaining=Decimal(n); total=Decimal(0)
    for p,q in sorted(book['no' if side=='yes' else 'yes'],reverse=True):
        ask=Decimal(1)-Decimal(str(p))
        if ask>Decimal(str(limit)): break
        take=min(remaining,Decimal(str(q))); total+=take*ask; remaining-=take
        if not remaining: break
    if remaining: return None
    # Two cents per whole contract is a conservative single-contract fee reserve
    # under the existing quadratic fee assumption, not a guarantee for fractional fills.
    f=n*fee(1,.5)
    return dict(vwap=float(total/n),fee=f,cost=float(total)+f)

def decide(s,p,balance):
    if not s.get('paired') or not math.isfinite(p) or not 0<=p<=1 or not math.isfinite(balance) or balance<=0: return None
    b=s['book']; options=[]
    for side,prob in [('yes',p),('no',1-p)]:
        opp=b['no' if side=='yes' else 'yes']
        limit=round(1-opp[0][0]+RESERVE,4)
        if not 0<limit<1: continue
        for n in range(10,0,-1):
            d=depth_cost(b,side,n,limit)
            if d is None: continue
            # Size and qualify against worst allowed purchase price, not best displayed VWAP.
            cost=n*limit+d['fee']; unit=cost/n; edge=prob-unit
            if unit>=1 or edge<MIN_EDGE: continue
            if cost>balance*min(.02,.25*edge/(1-unit)) or cost>balance: continue
            options.append(dict(side=side,quantity=n,limit=limit,probability=prob,edge=edge,
                max_cost=cost,decision_depth=d))
            break
    return max(options,key=lambda t:(t['edge'],t['side']),default=None)

def checks(samples,decision,t):
    out={}
    for d in DELAYS:
        a=[s['book'] for s in samples if 'book' in s and decision+d<=s['book']['request']<=s['book']['time']<=decision+d+1.5]
        b=min(a,key=lambda s:s['request']) if a else None
        if b is None: out[str(d)]=None; continue
        c=depth_cost(b,t['side'],t['quantity'],t['limit'])
        out[str(d)]=dict(c or {},status='DEPTH_SUPPORTED' if c else 'NO_DEPTH',time=b['time'],request=b['request'])
    return out

def summarize(events):
    windows={}; results={}; last_close=-math.inf
    for e in events:
        t=e['ticker']
        if e['event']=='window':
            if t in windows or e['close']<=last_close: raise ValueError('Duplicate or unordered window')
            windows[t]=e; last_close=e['close']
        elif e['event']=='settlement':
            if t not in windows or t in results or e['result'] not in ('yes','no') or e['time']<windows[t]['close']:
                raise ValueError('Invalid settlement')
            results[t]=e['result']
        else: raise ValueError('Unknown journal event')
    def report(ts):
        total=dict(markets=len(ts),settled=sum(t in results for t in ts),samples=sum(windows[t]['sample_count'] for t in ts),
                   paired_samples=sum(windows[t]['paired_count'] for t in ts),policies={})
        for m in MODES:
            stats=dict(decisions=0,proposed=0,scenarios={str(d):dict(supported=0,rejected=0,missing=0,settled=0,pnl=0.,cost=0.,expected=0.,wins=0) for d in DELAYS})
            for ticker in ts:
                w=windows[ticker]; dec=w['decisions'].get(m)
                if dec is None: continue
                stats['decisions']+=1; trade=dec.get('trade')
                if not trade: continue
                stats['proposed']+=1
                for d,r in stats['scenarios'].items():
                    c=dec['checks'].get(d)
                    if c is None: r['missing']+=1
                    elif c['status']=='NO_DEPTH': r['rejected']+=1
                    elif c['status']=='DEPTH_SUPPORTED':
                        r['supported']+=1
                        if ticker in results:
                            win=int(trade['side']==results[ticker]); r['settled']+=1; r['wins']+=win
                            r['cost']+=c['cost']; r['pnl']+=trade['quantity']*win-c['cost']
                            r['expected']+=trade['quantity']*trade['probability']-c['cost']
                    else: raise ValueError('Invalid depth status')
            for r in stats['scenarios'].values(): r['roi']=r['pnl']/r['cost'] if r['cost'] else None
            total['policies'][m]=stats
        total['no_trade']=dict(trades=0,pnl=0.)
        return total
    pilot=[t for t,e in windows.items() if e['cohort']=='pilot']
    hold=[t for t,e in windows.items() if e['cohort']=='holdout']
    if list(windows)!=pilot+hold or len(pilot)>PILOT or len(hold)>HOLDOUT or (hold and len(pilot)!=PILOT):
        raise ValueError('Invalid forward cohort order')
    settled=sum(t in results for t in hold)
    return dict(version=VERSION,pilot=report(pilot),holdout=dict(target=HOLDOUT,markets=len(hold),settled=settled,
        status='LOCKED_COMPLETE' if settled==HOLDOUT else 'COLLECTING_LOCKED',
        report=report(hold) if settled==HOLDOUT else None),
        pending=len(windows)-len(results),scope='Public REST depth snapshots; no actual orders or fills')

def timed(url):
    start=time.time()
    try:
        raw=get(url,timeout=1.2); end=time.time()
        if not 0<=end-start<=1.5: return dict(request=start,time=end,error='slow response')
        return dict(request=start,time=end,payload=raw)
    except (OSError,ValueError,TypeError,KeyError) as e:
        return dict(request=start,time=time.time(),error=str(e)[:250])

def sample(pool,ticker):
    urls=[BASE+'/markets/'+quote(ticker,safe='')+'/orderbook?depth=10',
          'https://api.exchange.coinbase.com/products/BTC-USD/book?level=1',
          'https://www.bitstamp.net/api/v2/order_book/btcusd/?group=1',
          'https://data-api.binance.vision/api/v3/depth?symbol=BTCUSDT&limit=10']
    raw=list(pool.map(timed,urls))
    out=dict(request=min(v['request'] for v in raw),time=max(v['time'] for v in raw),
        timing={k:{n:v for n,v in r.items() if n!='payload'} for k,r in zip(SOURCES,raw)})
    for k,r in zip(SOURCES,raw):
        if 'payload' not in r: continue
        try:
            if k=='kalshi': out['book']=snapshot(r['payload'],r['request'],r['time'])
            elif k=='binance': out[k]=spot_book(r['payload'])
            else: out[k]=usd_book(r['payload'],r['time'])
        except (ValueError,TypeError,KeyError,ArithmeticError,IndexError) as e:
            out['timing'][k]['parse_error']=str(e)[:250]
    out['paired']=all(k in out for k in ('book','coinbase','bitstamp','binance')) and paired(raw)
    return out

def observe(pool,m,cohort,end):
    close=timestamp(m['close_time']); ticker=m['ticker']
    samples=[]; decisions={}; attempted=set(); last_slot=-1
    # 12 to 1 minutes remaining, opportunities every 15s, first qualifying
    # proposal per mode per market. Full captured sample stream is preserved.
    while time.time()<min(close-30,end):
        start=time.monotonic(); s=sample(pool,ticker); samples.append(s)
        slot=int((s['request']-(close-720))//15)
        if 0<=slot<=44 and slot>last_slot and s['paired'] and s['time']<=close-60:
            prior=[v for v in samples[:-1] if v['paired'] and 5<=s['time']-v['time']<=12]
            if prior:
                last_slot=slot
                for mode in MODES:
                    if mode in attempted: continue
                    p=signal(s,prior[-1],mode)
                    if p is None: continue
                    t=decide(s,p,2000.)
                    when=time.time()
                    if when-s['time']>.25 or when>=close-60: continue
                    # Last no-trade observation retained; first proposal frozen.
                    decisions[mode]=dict(time=when,p=p,mid=s['book']['mid'],trade=t,checks={})
                    if t: attempted.add(mode)
        time.sleep(max(0.,PERIOD-(time.monotonic()-start)))
    for mode,d in decisions.items():
        if d['trade']: d['checks']=checks(samples,d['time'],d['trade'])
    return dict(event='window',version=VERSION,ticker=ticker,cohort=cohort,close=close,time=time.time(),
        strike=m.get('floor_strike'),sample_count=len(samples),paired_count=sum(s['paired'] for s in samples),
        decisions=decisions),samples

def canonical(v): return json.dumps(v,sort_keys=True,allow_nan=False,separators=(',',':')).encode()

def write(path,payload):
    temp=path.with_suffix(path.suffix+'.tmp')
    with temp.open('wb') as f: f.write(payload); f.flush(); os.fsync(f.fileno())
    temp.replace(path)

def main(minutes,state_dir):
    state=Path(state_dir); journal=state/'forward.jsonl'; manifest=state/'FORWARD_MANIFEST.json'
    if not journal.is_file(): raise ValueError('Missing durable journal')
    events=[json.loads(line) for line in journal.read_text().splitlines() if line.strip()]
    summarize(events)
    def git(*args): subprocess.run(['git','-C',str(state),*args],check=True,timeout=90)
    def checkpoint(paths,msg):
        git('add',*paths); git('commit','-m',msg); git('push','origin','HEAD:refs/heads/'+BRANCH)
    # Exact source freeze, including imported data/fee helpers.
    src=Path(__file__).resolve().parent
    hashes={name:hashlib.sha256((src/name).read_bytes()).hexdigest() for name in ('king_forward.py','paper.py','micro.py','prospective.py','prices.py')}
    frozen=dict(version=VERSION,source_sha256=hashes,pilot=PILOT,holdout=HOLDOUT,modes=MODES,delays=DELAYS,
        min_edge=MIN_EDGE,reserve=RESERVE,period=PERIOD)
    frozen=json.loads(canonical(frozen))
    if manifest.exists():
        old=json.loads(manifest.read_text()); started=old.pop('started')
        if old!=frozen: raise ValueError('Frozen manifest changed; create a new version/cohort')
    else:
        if events: raise ValueError('Missing freeze manifest')
        started=time.time()
        if started<=AFTER: raise ValueError('Clock before research freeze')
        write(manifest,canonical(dict(frozen,started=started))); checkpoint([manifest.name],'Freeze forward research manifest')
    def record(e,samples=None):
        paths=[journal.name,'FORWARD_REPORT.json']
        if samples is not None:
            if not re.fullmatch(r'KXBTC15M-[A-Za-z0-9-]+',e['ticker']): raise ValueError('Unsafe ticker')
            path=Path('forward_observations')/(e['ticker']+'.json.gz')
            (state/path).parent.mkdir(exist_ok=True)
            if (state/path).exists(): raise ValueError('Snapshot already exists')
            payload=gzip.compress(canonical(samples),mtime=0)
            write(state/path,payload); paths.append(str(path))
            e.update(snapshot_path=str(path),snapshot_sha256=hashlib.sha256(payload).hexdigest())
        new=events+[e]; report=summarize(new)
        with journal.open('ab') as f: f.write(canonical(e)+b'\n'); f.flush(); os.fsync(f.fileno())
        write(state/'FORWARD_REPORT.json',canonical(report))
        checkpoint(paths,'Forward '+e['event']+' '+e['ticker'])
        events.append(e)
        # Do not print individual holdout settlements or results.
        print(json.dumps(dict(event=e['event'],ticker=e['ticker'],report=report),allow_nan=False),flush=True)
    for e in events:
        if e['event']=='window':
            p=state/e['snapshot_path']
            if hashlib.sha256(p.read_bytes()).hexdigest()!=e['snapshot_sha256']: raise ValueError('Archive digest mismatch')
    series=get(BASE+'/series/KXBTC15M')['series']
    if series['fee_type']!='quadratic' or float(series['fee_multiplier'])!=1: raise ValueError('Fee assumption mismatch')
    seen={e['ticker']:e for e in events if e['event']=='window'}
    pending=dict(seen)
    for e in events:
        if e['event']=='settlement': pending.pop(e['ticker'],None)
    end=time.time()+minutes*60
    with ThreadPoolExecutor(max_workers=4) as pool:
        while time.time()<end+900:
            for ticker,e in list(pending.items()):
                if time.time()<e['close']: continue
                try:
                    m=get(BASE+'/markets/'+quote(ticker,safe=''))['market']
                    if m['status'] not in ('settled','finalized') or m['result'] not in ('yes','no') or not m.get('settlement_ts'): continue
                    st=timestamp(m['settlement_ts'])
                    if not e['close']<=st<=time.time(): continue
                except (OSError,ValueError,KeyError,TypeError) as exc:
                    print('Settlement unavailable',ticker,str(exc)[:150],flush=True); continue
                record(dict(event='settlement',ticker=ticker,time=time.time(),settlement_ts=st,result=m['result']))
                pending.pop(ticker)
            if time.time()>=end or len(seen)>=PILOT+HOLDOUT:
                if not pending: break
                time.sleep(10); continue
            try:
                markets=get(BASE+'/markets?'+urlencode(dict(series_ticker='KXBTC15M',status='open',limit=100)))['markets']
                now=time.time()
                eligible=[]
                for m in markets:
                    close=timestamp(m['close_time'])
                    if m['ticker'].startswith('KXBTC15M-') and m['ticker'] not in seen and close-900>started and close>max((e['close'] for e in seen.values()),default=0) and close-735<=now<=close-725 and close-30<=end:
                        eligible.append(m)
            except (OSError,ValueError,KeyError,TypeError) as e:
                print('Discovery unavailable',str(e)[:150],flush=True); time.sleep(3); continue
            if not eligible: time.sleep(2); continue
            m=min(eligible,key=lambda m:timestamp(m['close_time']))
            cohort='pilot' if len(seen)<PILOT else 'holdout'
            e,raw=observe(pool,m,cohort,end)
            record(e,raw); seen[e['ticker']]=e; pending[e['ticker']]=e
    report=summarize(events); Path('forward_session.json').write_bytes(canonical(report))
    print(json.dumps(report,allow_nan=False),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--minutes',type=int,choices=(30,60,105),default=30); p.add_argument('--state-dir',required=True)
    a=p.parse_args(); main(a.minutes,a.state_dir)
