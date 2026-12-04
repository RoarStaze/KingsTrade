"""M47: separately frozen forward-v2 pilot, persistent confirmed feed identity; no orders."""
import argparse,gzip,hashlib,json,math,os,re,subprocess,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote,urlencode
from statistics import mean
from paper import BASE,get
from prices import timestamp
from king_forward import (PILOT,HOLDOUT,MODES,DELAYS,PERIOD,MIN_EDGE,RESERVE,
    decide,checks,canonical,write,summarize as prior_summary,signal as prior_signal)
from king_resilient import Probe,evaluate_group,source_report,eligible,summarize as group_summary,market
from king_feedcheck import distribution

VERSION='forward-v2'
BRANCH='forward-v2-state'
AFTER=timestamp('2026-12-04T07:43:46Z')
VENUES=('bitstamp','gemini')
SOURCES=('kalshi','binance')+VENUES
BACKUPS=('kraken','coinbase_public')
TRANSPORT='persistent'
MIN_WINDOW_SAMPLES=100
MIN_COVERAGE=.80

def pack(rows,now):
    # Preserve each actual venue identity and measured request times.
    timings={k:{n:v for n,v in rows.get(k,{}).items() if n!='book'} for k in SOURCES}
    requests=[v['request'] for v in timings.values() if 'request' in v]
    receipts=[v['time'] for v in timings.values() if 'time' in v]
    out=dict(request=min(requests,default=now),time=max(receipts,default=now),timing=timings)
    for k in SOURCES:
        r=rows.get(k,{})
        if r.get('book') is not None and 'error' not in r:
            out['book' if k=='kalshi' else k]=r['book']
    quality=evaluate_group(rows,VENUES)
    out['paired']=quality['accepted'] and out['time']<=now
    out['quality']=quality
    return out

def signal(cur,prior,mode):
    if mode!='usd': return prior_signal(cur,prior,mode)
    if not cur.get('paired') or not prior.get('paired') or not 5<=cur['time']-prior['time']<=12: return None
    b=cur['book']; m=b['mid']; old=prior['book']['mid']
    moves=[math.log(cur[k]['mid']/prior[k]['mid'])*10000 for k in VENUES]
    if moves[0]*moves[1]<=0: return m
    move=math.copysign(min(map(abs,moves)),moves[0])
    d=max(-.10,min(.10,.005*move-(m-old)))
    return max(.001,min(.999,m+.25*(b['weighted_mid']-m)+d))

def healthy(w):
    n=w['sample_count']; p=w['paired_count']
    return isinstance(n,int) and isinstance(p,int) and n>=MIN_WINDOW_SAMPLES and 0<=p<=n and p/n>=MIN_COVERAGE

def pilot_ready(events):
    ws=[e for e in events if e['event']=='window' and e.get('cohort')=='pilot']
    done={e['ticker'] for e in events if e['event']=='settlement'}
    return len(ws)==PILOT and all(healthy(w) and w['ticker'] in done for w in ws)

def pilot_blocked(events):
    return any(not healthy(w) for w in events if w['event']=='window' and w.get('cohort')=='pilot')

def validate_events(events):
    prefix=[]; seen={}; settled=set()
    for e in events:
        t=e['ticker']
        if e['event']=='window':
            if e.get('version')!=VERSION or e.get('cohort') not in ('pilot','holdout') or t in seen:
                raise ValueError('Invalid V2 window identity')
            if not 0<=e['paired_count']<=e['sample_count']: raise ValueError('Invalid coverage')
            if e['cohort']=='holdout' and not pilot_ready(prefix): raise ValueError('Pilot gate not satisfied')
            seen[t]=e
        elif e['event']=='settlement':
            if t not in seen or t in settled or not seen[t]['close']<=e['settlement_ts']<=e['time']:
                raise ValueError('Invalid V2 settlement chronology')
            settled.add(t)
        else: raise ValueError('Unknown event')
        prefix.append(e)

def diagnostics(events,cohort):
    ws=[e for e in events if e['event']=='window' and e['cohort']==cohort]
    outcomes={e['ticker']:e['result'] for e in events if e['event']=='settlement'}
    data={}
    for mode in MODES:
        all_scores=[]; selected=[]
        for w in ws:
            if w['ticker'] not in outcomes: continue
            y=int(outcomes[w['ticker']]=='yes')
            f=w.get('first_evaluation',{}).get(mode)
            if f is not None: all_scores.append(((f-y)**2,f,y))
            dec=w['decisions'].get(mode)
            if dec and dec.get('trade'):
                t=dec['trade']; win=int(t['side']==outcomes[w['ticker']])
                selected.append((t['probability'],win))
        data[mode]=dict(matched_scores=len(all_scores),
            brier=mean(v[0] for v in all_scores) if all_scores else None,
            selected_proposals=len(selected),
            selected_predicted=mean(v[0] for v in selected) if selected else None,
            selected_actual=mean(v[1] for v in selected) if selected else None)
    return data

def summarize(events):
    validate_events(events)
    r=prior_summary(events); r['version']=VERSION
    r['pilot_ready']=pilot_ready(events); r['pilot_blocked']=pilot_blocked(events)
    r['pilot']['healthy_windows']=sum(healthy(w) for w in events if w['event']=='window' and w['cohort']=='pilot')
    r['pilot']['calibration']=diagnostics(events,'pilot')
    if r['holdout']['report'] is not None:
        r['holdout']['report']['calibration']=diagnostics(events,'holdout')
        r['holdout']['report']['healthy_windows']=sum(healthy(w) for w in events if w['event']=='window' and w['cohort']=='holdout')
    elif r['pilot_blocked']: r['holdout']['status']='BLOCKED_PILOT_QUALITY'
    elif not r['pilot_ready']: r['holdout']['status']='LOCKED_PILOT'
    return r

def collect(pool,probe,ticker,keys=SOURCES):
    return dict(zip(keys,pool.map(lambda k:probe.fetch(k,ticker,TRANSPORT),keys)))

def preflight(pool,probe):
    groups=[]; backups=[]
    for i in range(20):
        start=time.monotonic()
        try: groups.append(collect(pool,probe,market()))
        except (OSError,ValueError,KeyError,TypeError): groups.append({})
        time.sleep(max(0.,PERIOD-(time.monotonic()-start)))
    # Backup checks are diagnostics only: no substitution during a frozen cohort.
    for i in range(3):
        try: backups.append(collect(pool,probe,market(),BACKUPS))
        except (OSError,ValueError,KeyError,TypeError): backups.append({})
        time.sleep(PERIOD)
    group=group_summary(groups,VENUES)
    report=dict(version=VERSION,group=group,
        primary={k:source_report(groups,k) for k in SOURCES},
        backup={k:source_report(backups,k) for k in BACKUPS},
        status='READY' if eligible(group) else 'NOT_READY')
    Path('forward_v2_preflight.json').write_bytes(canonical(report))
    print('FORWARD_V2_PREFLIGHT',json.dumps(report,allow_nan=False),flush=True)
    return report['status']=='READY'

def observe(pool,probe,m,cohort,end):
    close=timestamp(m['close_time']); ticker=m['ticker']
    samples=[]; groups=[]; decisions={}; attempted=set(); last_slot=-1; first={}
    while time.time()<min(close-30,end):
        start=time.monotonic(); raw=collect(pool,probe,ticker); groups.append(raw)
        s=pack(raw,time.time()); samples.append(s)
        slot=int((s['request']-(close-720))//15)
        if 0<=slot<=44 and slot>last_slot and s['paired'] and s['time']<=close-60:
            prior=[v for v in samples[:-1] if v['paired'] and 5<=s['time']-v['time']<=12]
            if prior:
                last_slot=slot
                for mode in MODES:
                    if mode in attempted: continue
                    p=signal(s,prior[-1],mode)
                    if p is None: continue
                    t=decide(s,p,2000.); when=time.time()
                    if when-s['time']>.25 or when>=close-60: continue
                    first.setdefault(mode,p)
                    decisions[mode]=dict(time=when,p=p,mid=s['book']['mid'],trade=t,checks={})
                    if t: attempted.add(mode)
        if any(k in probe.blocked for k in SOURCES): break
        time.sleep(max(0.,PERIOD-(time.monotonic()-start)))
    for d in decisions.values():
        if d['trade']: d['checks']=checks(samples,d['time'],d['trade'])
    quality=group_summary(groups,VENUES)
    return dict(event='window',version=VERSION,ticker=ticker,cohort=cohort,close=close,time=time.time(),
        strike=m.get('floor_strike'),sample_count=len(samples),paired_count=sum(s['paired'] for s in samples),
        decisions=decisions,first_evaluation=first,
        quality=dict(group=quality,sources={k:source_report(groups,k) for k in SOURCES})),samples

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
    hashes={name:hashlib.sha256((src/name).read_bytes()).hexdigest() for name in ('king_forward_v2.py','king_forward.py','king_resilient.py','king_feedcheck.py','paper.py','micro.py','prospective.py','prices.py')}
    frozen=dict(version=VERSION,source_sha256=hashes,pilot=PILOT,holdout=HOLDOUT,modes=MODES,delays=DELAYS,
        min_edge=MIN_EDGE,reserve=RESERVE,period=PERIOD,venues=VENUES,transport=TRANSPORT,
        min_window_samples=MIN_WINDOW_SAMPLES,min_coverage=MIN_COVERAGE,requests_version='2.32.5',
        qualification_run=47291239651)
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
    import requests
    if requests.__version__!='2.32.5': raise ValueError('HTTP client version mismatch')
    probe=Probe()
    try:
        with ThreadPoolExecutor(max_workers=4) as pre:
            if not preflight(pre,probe): raise SystemExit('V2 preflight NOT_READY')
        collect_session(minutes,events,seen,pending,record,probe,started)
    finally:
        probe.close()

def collect_session(minutes,events,seen,pending,record,probe,started):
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
            if time.time()>=end or len(seen)>=PILOT+HOLDOUT or pilot_blocked(events) or any(k in probe.blocked for k in SOURCES):
                if not pending: break
                time.sleep(10); continue
            if len(seen)>=PILOT and not pilot_ready(events):
                time.sleep(5); continue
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
            e,raw=observe(pool,probe,m,cohort,end)
            record(e,raw); seen[e['ticker']]=e; pending[e['ticker']]=e
    report=summarize(events); Path('forward_v2_session.json').write_bytes(canonical(report))
    print(json.dumps(report,allow_nan=False),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--minutes',type=int,choices=(30,60,105),default=30); p.add_argument('--state-dir',required=True)
    a=p.parse_args(); main(a.minutes,a.state_dir)
