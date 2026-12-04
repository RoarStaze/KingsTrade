"""M45: inspect actual saved pilot failures and verify live feed readiness; read-only."""
import argparse,gzip,hashlib,json,math,time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from paper import BASE,get
from king_forward import SOURCES,sample,paired
from prices import timestamp

MIN_SAMPLES=20
MIN_PAIRED=.80
KEYS=dict(kalshi='book',coinbase='coinbase',bitstamp='bitstamp',binance='binance')

def distribution(xs):
    a=sorted(x for x in xs if math.isfinite(x))
    if not a: return None
    def q(p):
        i=(len(a)-1)*p; lo=int(i); hi=math.ceil(i)
        return round(a[lo]+(a[hi]-a[lo])*(i-lo),3)
    return dict(n=len(a),min=q(0),p50=q(.5),p95=q(.95),max=q(1))

def analyze(samples):
    sources={k:dict(valid=0,transport_errors=0,parse_errors=0,missing=0,
                    errors=Counter(),rtt=[],age=[],missing_exchange_timestamp=0) for k in SOURCES}
    reasons=Counter(); combinations=Counter(); failures=0; count=0
    span=[]; skew=[]
    for s in samples:
        ts=s.get('timing',{}); timings=[]; flags=set(); valid=True
        for k in SOURCES:
            a=sources[k]; t=ts.get(k); key=KEYS[k]; error=ts.get(key+'_parse_error')
            if not isinstance(t,dict):
                a['missing']+=1; a['errors']['Missing request timing']+=1
                flags.add('missing_feed'); valid=False; continue
            if 'error' in t:
                a['transport_errors']+=1; a['errors'][str(t['error'])]+=1
                flags.add('transport_error'); valid=False
            if error is not None:
                a['parse_errors']+=1; a['errors'][str(error)]+=1
                flags.add('parse_error'); valid=False
            if key in s and 'error' not in t and error is None:
                a['valid']+=1
                if k in ('coinbase','bitstamp'):
                    stamp=s[key].get('exchange_time')
                    if stamp is None: a['missing_exchange_timestamp']+=1
                    elif isinstance(stamp,(float,int)) and math.isfinite(stamp) and isinstance(t.get('time'),(float,int)):
                        a['age'].append((t['time']-stamp)*1000)
            elif key not in s and error is None and 'error' not in t:
                a['missing']+=1; a['errors']['No parsed book']+=1; valid=False
            if key not in s:
                flags.add('missing_feed'); valid=False
            try:
                start,end=t['request'],t['time']
                if not all(isinstance(x,(int,float)) and math.isfinite(x) for x in (start,end)) or end<start:
                    raise ValueError('Invalid timing')
                timings.append(t); a['rtt'].append((end-start)*1000)
                if end-start>1.5: flags.add('request_latency')
            except (TypeError,ValueError,KeyError):
                flags.add('invalid_timing'); valid=False
        if len(timings)==len(SOURCES):
            window=max(t['time'] for t in timings)-min(t['request'] for t in timings)
            delta=max(t['time'] for t in timings)-min(t['time'] for t in timings)
            span.append(window*1000); skew.append(delta*1000)
            if window>1.5: flags.add('request_span')
            if delta>.75: flags.add('receipt_skew')
        expected=valid and len(timings)==len(SOURCES) and paired(timings)
        recorded=s.get('paired') is True
        if expected!=recorded: flags.add('flag_mismatch')
        if recorded and expected: count+=1
        else:
            failures+=1
            if not flags: flags.add('unexplained')
            reasons.update(flags); combinations['+'.join(sorted(flags))]+=1
    result={}
    for k,a in sources.items():
        rtt=distribution(a.pop('rtt')); age=distribution(a.pop('age'))
        result[k]=dict(a,rtt_ms=rtt,exchange_age_ms=age)
    return dict(samples=len(samples),paired=count,failed=failures,
        paired_fraction=count/len(samples) if samples else 0.,
        sources=result,rejections=dict(reasons),failure_combinations=dict(combinations),
        request_span_ms=distribution(span),receipt_skew_ms=distribution(skew))

def ready(report):
    return report['samples']>=MIN_SAMPLES and report['paired_fraction']>=MIN_PAIRED and not report['rejections'].get('flag_mismatch') and all(
        v['valid']/report['samples']>=MIN_PAIRED for v in report['sources'].values())

def archive_audit(state):
    state=Path(state); journal=state/'forward.jsonl'
    if not journal.is_file(): raise ValueError('Missing pilot journal')
    rows=[json.loads(line) for line in journal.read_text().splitlines() if line.strip()]
    result=[]; all_samples=[]
    for e in rows:
        if e['event']!='window' or e.get('cohort')!='pilot': continue
        p=(state/e['snapshot_path']).resolve()
        if not p.is_relative_to(state.resolve()): raise ValueError('Unsafe snapshot path')
        raw=p.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=e['snapshot_sha256']: raise ValueError('Snapshot digest mismatch')
        ss=json.loads(gzip.decompress(raw))
        if not isinstance(ss,list) or len(ss)!=e['sample_count'] or sum(s.get('paired') is True for s in ss)!=e['paired_count']:
            raise ValueError('Snapshot count mismatch')
        result.append(dict(ticker=e['ticker'],sha256=e['snapshot_sha256'],report=analyze(ss)))
        all_samples.extend(ss)
    return dict(pilot_windows=len(result),windows=result,aggregate=analyze(all_samples))

def live_probe():
    samples=[]; tickers=Counter(); discovery_errors=Counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for _ in range(MIN_SAMPLES):
            start=time.monotonic()
            try:
                data=get(BASE+'/markets?'+urlencode(dict(series_ticker='KXBTC15M',status='open',limit=100)),timeout=3)
                now=time.time()
                ms=[m for m in data['markets'] if m['ticker'].startswith('KXBTC15M-') and timestamp(m['close_time'])>now+5]
                if not ms: raise ValueError('No active KXBTC15M market')
                ticker=min(ms,key=lambda m:timestamp(m['close_time']))['ticker']
                tickers[ticker]+=1
                samples.append(sample(pool,ticker))
            except (OSError,ValueError,KeyError,TypeError,ArithmeticError) as exc:
                discovery_errors[str(exc)[:250]]+=1
            time.sleep(max(0.,2.-(time.monotonic()-start)))
    report=analyze(samples)
    return dict(report,discovery_errors=dict(discovery_errors),tickers=dict(tickers),
        attempts=MIN_SAMPLES,status='READY' if ready(report) else 'NOT_READY')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--state-dir',required=True)
    p.add_argument('--require-ready',action='store_true')
    args=p.parse_args()
    archive=archive_audit(args.state_dir)
    print('SAVED_PILOT_AUDIT',json.dumps(archive,allow_nan=False),flush=True)
    live=live_probe()
    report=dict(version='feedcheck-v1',archive=archive,live=live,
        gate=dict(min_samples=MIN_SAMPLES,min_paired_fraction=MIN_PAIRED,
                  unchanged_pair_rules=True),status=live['status'])
    Path('king_feedcheck_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    print('LIVE_FEED_DIAGNOSTICS',json.dumps(report,allow_nan=False),flush=True)
    if args.require_ready and live['status']!='READY':
        raise SystemExit('Preflight NOT_READY: refusing full forward collection. Review king_feedcheck_report.json.')

if __name__=='__main__': main()
