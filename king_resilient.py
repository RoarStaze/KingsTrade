"""M46: read-only endpoint and connection reuse experiment; no cohort writes."""
import json,math,time
from pathlib import Path
from collections import Counter
from itertools import combinations
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote,urlencode
from paper import BASE,get
from king_forward import usd_book,paired
from micro import snapshot
from prospective import spot_book
from king_feedcheck import distribution
from prices import timestamp

USD=('bitstamp','kraken','gemini','coinbase_public')
SOURCES=('kalshi','binance')+USD
TRANSPORTS=('cold','persistent')
N=20
MIN_PAIRED=.80
PAIRS=tuple(combinations(USD,2))
URLS=dict(binance='https://data-api.binance.vision/api/v3/depth?symbol=BTCUSDT&limit=10',
    bitstamp='https://www.bitstamp.net/api/v2/order_book/btcusd/?group=1',
    kraken='https://api.kraken.com/0/public/Depth?pair=XBTUSD&count=10',
    gemini='https://api.gemini.com/v1/book/BTCUSD?limit_bids=10&limit_asks=10',
    coinbase_public='https://api.coinbase.com/api/v3/brokerage/market/product_book?product_id=BTC-USD&limit=10')

def normalize(source,raw,request,received):
    if not 0<=received-request<=1.5: raise ValueError('Slow response')
    if source=='kalshi': return snapshot(raw,request,received)
    if source=='binance': return dict(spot_book(raw),exchange_time=None)
    if source=='bitstamp':
        b=usd_book(raw,received)
        if b['exchange_time'] is None: raise ValueError('Missing Bitstamp snapshot timestamp')
        return b
    if source=='kraken':
        if raw['error']: raise ValueError('Kraken API error: '+str(raw['error'])[:150])
        result=raw['result']
        if len(result)!=1 or next(iter(result)) not in ('XXBTZUSD','XBTUSD','BTCUSD'):
            raise ValueError('Unexpected Kraken pair')
        # Per-level timestamps are not a snapshot publication clock.
        raw=next(iter(result.values()))
        return usd_book({k:raw[k] for k in ('bids','asks')})
    if source=='gemini':
        # Gemini explicitly documents the level timestamp as a dummy value.
        return usd_book({k:[[v['price'],v['amount']] for v in raw[k]] for k in ('bids','asks')})
    if source=='coinbase_public':
        b=raw['pricebook']
        if b['product_id']!='BTC-USD' or not b.get('time'): raise ValueError('Wrong pair or missing timestamp')
        return usd_book(dict(time=b['time'],**{k:[[v['price'],v['size']] for v in b[k]] for k in ('bids','asks')}),received)
    raise ValueError('Unknown source')

def evaluate_group(rows,venues):
    if len(venues)!=2 or len(set(venues))!=2 or any(v not in USD for v in venues):
        raise ValueError('Two independent BTC/USD exchanges required')
    keys=('kalshi','binance')+tuple(venues)
    selected=[rows.get(k,{}) for k in keys]
    failures=[]; span=skew=None
    if any(r.get('book') is None or 'error' in r for r in selected): failures.append('missing_or_invalid_book')
    if all('request' in r and 'time' in r for r in selected):
        span=(max(r['time'] for r in selected)-min(r['request'] for r in selected))*1000
        skew=(max(r['time'] for r in selected)-min(r['time'] for r in selected))*1000
        if not paired(selected): failures.append('timing_gate')
    else: failures.append('missing_timing')
    divergence=None
    a,b=[rows.get(v,{}).get('book') for v in venues]
    if a is not None and b is not None:
        divergence=abs(math.log(a['mid']/b['mid']))*10000
    return dict(accepted=not failures,reasons=failures,request_span_ms=span,
                receipt_skew_ms=skew,usd_divergence_bps=divergence)

def eligible(report):
    return report['attempts']==N and report['accepted']>=math.ceil(N*MIN_PAIRED) and report['paired_fraction']>=MIN_PAIRED and report['receipt_skew_ms'] is not None

def choose(reports):
    candidates=[(k,r) for k,r in reports.items() if eligible(r)]
    if not candidates: return None
    return min(candidates,key=lambda kv:(-kv[1]['accepted'],kv[1]['receipt_skew_ms']['p95'],kv[0]))[0]

def summarize(groups,venues):
    results=[evaluate_group(g,venues) for g in groups]
    n=len(results); accepted=sum(r['accepted'] for r in results)
    return dict(attempts=n,accepted=accepted,paired_fraction=accepted/n if n else 0.,
                rejections=dict(Counter(k for r in results for k in r['reasons'])),
                **{k:distribution([r[k] for r in results if r[k] is not None]) for k in ('request_span_ms','receipt_skew_ms','usd_divergence_bps')})

def source_report(groups,source):
    rs=[g.get(source,{}) for g in groups]
    valid=[r for r in rs if r.get('book') is not None and 'error' not in r]
    ages=[(r['time']-r['book']['exchange_time'])*1000 for r in valid if r['book'].get('exchange_time') is not None]
    return dict(attempts=len(rs),valid=len(valid),errors=dict(Counter(r.get('error','missing book') for r in rs if r not in valid)),
                http_status=dict(Counter(str(r['status']) for r in rs if 'status' in r)),
                rtt_ms=distribution([(r['time']-r['request'])*1000 for r in rs if 'request' in r and 'time' in r]),
                exchange_age_ms=distribution(ages),receipt_only=len(valid)-len(ages))

class Probe:
    def __init__(self):
        import requests
        self.requests=requests; self.sessions={k:requests.Session() for k in SOURCES}
        self.blocked={}
    def close(self):
        for s in self.sessions.values(): s.close()
    def fetch(self,source,ticker,transport):
        if source in self.blocked: return dict(error='Stopped after '+self.blocked[source])
        session=self.sessions[source] if transport=='persistent' else self.requests.Session()
        url=BASE+'/markets/'+quote(ticker,safe='')+'/orderbook?depth=10' if source=='kalshi' else URLS[source]
        start=time.time()
        out=dict(request=start)
        try:
            # No credentials, redirects, retries, proxy changes or access-control bypass.
            with session.get(url,timeout=(1.2,1.2),allow_redirects=False,headers={'Accept':'application/json','Cache-Control':'no-cache'}) as r:
                end=time.time(); out.update(time=end,status=r.status_code)
                if r.status_code!=200:
                    error='HTTP '+str(r.status_code)
                    if r.status_code in (401,403,429): self.blocked[source]=error
                    return dict(out,error=error)
                if r.headers.get('Age') is not None:
                    age=float(r.headers['Age'])
                    if not math.isfinite(age) or not 0<=age<=3: return dict(out,error='Stale or invalid HTTP Age')
                book=normalize(source,r.json(),start,end)
                if book is None: return dict(out,error='Missing parsed book')
                return dict(out,book=book)
        except (self.requests.RequestException,ValueError,KeyError,TypeError,ArithmeticError,IndexError) as e:
            out.setdefault('time',time.time())
            return dict(out,error=type(e).__name__+': '+str(e)[:180])
        finally:
            if transport=='cold': session.close()

def market():
    data=get(BASE+'/markets?'+urlencode(dict(series_ticker='KXBTC15M',status='open',limit=100)),timeout=3)
    now=time.time()
    ms=[m for m in data['markets'] if m['ticker'].startswith('KXBTC15M-') and timestamp(m['close_time'])>now+5]
    if not ms: raise ValueError('No active market')
    return min(ms,key=lambda m:timestamp(m['close_time']))['ticker']

def run():
    probe=Probe(); groups={k:[] for k in TRANSPORTS}; discovery=Counter()
    def one(pool,mode,keys):
        start=time.monotonic()
        try:
            ticker=market()
            results=dict(zip(keys,pool.map(lambda k:probe.fetch(k,ticker,mode),keys)))
        except (OSError,ValueError,KeyError,TypeError,ArithmeticError) as e:
            discovery[str(e)[:180]]+=1; results={}
        time.sleep(max(0.,2-(time.monotonic()-start)))
        return results
    try:
        with ThreadPoolExecutor(max_workers=len(SOURCES)) as pool:
            for i in range(N):
                # Alternation reduces systematic time-of-run effects.
                for mode in TRANSPORTS[::1 if i%2==0 else -1]:
                    groups[mode].append(one(pool,mode,SOURCES))
            reports={mode+':'+':'.join(pair):summarize(groups[mode],pair) for mode in TRANSPORTS for pair in PAIRS}
            selected=choose(reports)
            confirmation=None
            if selected:
                mode,*venues=selected.split(':')
                # New sessions for confirmation; no dependence on warm-up selection.
                probe.close()
                blocked=dict(probe.blocked); probe=Probe(); probe.blocked.update(blocked)
                confirmed=[one(pool,mode,('kalshi','binance',*venues)) for _ in range(N)]
                confirmation=dict(group=summarize(confirmed,venues),
                    sources={k:source_report(confirmed,k) for k in ('kalshi','binance',*venues)})
            report=dict(version='resilient-v1',scope='Public market-data readiness only, no orders or outcomes',
                gate=dict(attempts=N,min_paired=MIN_PAIRED,max_rtt=1.5,max_span=1.5,max_skew=.75),
                sources={mode:{k:source_report(groups[mode],k) for k in SOURCES} for mode in TRANSPORTS},
                candidates=reports,selected_candidate=selected,confirmation=confirmation,
                discovery_errors=dict(discovery),blocked=dict(probe.blocked),
                status='CONFIRMED_CANDIDATE' if confirmation and eligible(confirmation['group']) else 'NOT_READY')
            return report
    finally: probe.close()

if __name__=='__main__':
    report=run()
    Path('king_resilient_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    print('RESILIENT_FEED_REPORT',json.dumps(report,allow_nan=False),flush=True)
