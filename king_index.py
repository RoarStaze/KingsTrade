"""M38: independent BTC/USD reference reconstruction and economic ablations."""
import json,math,time,hashlib,os
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import urlencode
from urllib.request import urlopen,Request
from urllib.error import HTTPError,URLError
from statistics import median,mean
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from information import collect_spot
from king_reference import aligned,expand,probability
from horizons import grouped_splits
from synchronized import midpoint
from king_value import scan,select
from king_late import qualifies
from residual import EXPECTED_MODEL

SOURCES=('coinbase','bitstamp')
MODES=('anchor','direct','blend','dispersion')
MARGINS=(.01,.03,.05)
SCENARIOS=((.01,False),(.01,True),(.03,False),(.03,True))
STRESS=tuple((s,l) for s in (.01,.03,.05) for l in (False,True))
PRIMARY='composite:anchor:0.01'
MIN_COVERAGE=.95

def validated_bar(t,low,high,opened,close,volume):
    try:
        t=int(t); low,high,opened,close,volume=map(float,(low,high,opened,close,volume))
        if t%60 or not all(math.isfinite(x) for x in (low,high,opened,close,volume)):
            return None
        if not 0<low<=min(opened,close)<=max(opened,close)<=high or volume<0: return None
        return dict(t=t,end=t+60,close=close)
    except (ValueError,TypeError,OverflowError): return None

def parse_coinbase(r):
    try: return validated_bar(*r[:6])
    except (TypeError,IndexError): return None

def parse_bitstamp(r):
    try: return validated_bar(r['timestamp'],r['low'],r['high'],r['open'],r['close'],r['volume'])
    except (KeyError,TypeError): return None

def composite(a,b):
    # No imputation, stale quotes or currency conversion: both inputs BTC/USD.
    return {t:dict(t=t,end=t+60,close=(a[t]['close']+b[t]['close'])/2)
            for t in a.keys()&b.keys() if a[t]['end']==b[t]['end']==t+60}

def reference(a,b,asof,opened,strike):
    x=aligned(a,asof,opened,strike); y=aligned(b,asof,opened,strike)
    if x is None or y is None: return None
    return dict(x,divergence=x['ratio_distance']-y['ratio_distance'])

def forecasts(rows,mode,offset):
    ps=[]
    for r in rows:
        a=r['ref']; m=midpoint(r['target']); h=r['horizon']
        if mode not in MODES: raise ValueError('Unknown USD valuation method')
        dist=a['raw_distance']-offset if mode=='direct' else a['additive_distance']
        p=probability(dist,a['sigma'],h,abs(a['divergence']) if mode=='dispersion' else 0.)
        ps.append((p+m)/2 if mode=='blend' else p)
    return ps

def choose_groups(coverage):
    return [g for g,v in coverage.items() if all(v[k]>=MIN_COVERAGE for k in ('fit','calibration','validation'))]

def request_json(url):
    for n in range(3):
        try:
            with urlopen(Request(url,headers={'User-Agent':'KingsTrade-research/38','Accept':'application/json'}),timeout=20) as f:
                return json.load(f)
        except HTTPError as e:
            if e.code!=429 and e.code<500: raise
            if n==2: raise
            try: delay=float(e.headers.get('Retry-After','0'))
            except (TypeError,ValueError): delay=0
            time.sleep(min(30,max(2**(n+1),delay)))
        except (URLError,TimeoutError):
            if n==2: raise
            time.sleep(2**(n+1))

def save_atomic(path,obj):
    path=Path(path); tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(obj,allow_nan=False,separators=(',',':')))
    tmp.replace(path)

def collect(source,start,stop,resume=None):
    step=290*60 if source=='coinbase' else 990*60
    path=Path(source+'_usd_minutes.json')
    data={}; completed=set(); missing=[]
    if resume is not None and resume.exists():
        raw=json.loads(resume.read_text())
        if raw['source']!=source or raw['start']!=start or raw['stop']!=stop:
            raise ValueError('Resume source/range mismatch')
        data={int(k):v for k,v in raw['data'].items()}
        completed=set(raw['completed'])
    def checkpoint():
        save_atomic(path,dict(source=source,start=start,stop=stop,data=data,completed=sorted(completed),missing=missing))
    consecutive=0; fetched=0
    for lo in range(start,stop,step):
        if lo in completed: continue
        hi=min(lo+step,stop)
        try:
            if source=='coinbase':
                iso=lambda t:datetime.fromtimestamp(t,timezone.utc).isoformat()
                url='https://api.exchange.coinbase.com/products/BTC-USD/candles?'+urlencode(dict(start=iso(lo),end=iso(hi),granularity=60))
                payload=request_json(url)
                if not isinstance(payload,list): raise ValueError('Invalid Coinbase payload')
                parsed=[parse_coinbase(v) for v in payload]
            else:
                url='https://www.bitstamp.net/api/v2/ohlc/btcusd/?'+urlencode(dict(step=60,limit=1000,start=lo,end=hi-1,exclude_current_candle='true'))
                payload=request_json(url)
                parsed=[parse_bitstamp(v) for v in payload['data']['ohlc']]
            if any(v is None for v in parsed): raise ValueError('Invalid source candle')
            valid=[v for v in parsed if lo<=v['t']<hi and v['end']<=hi]
            if not valid: raise ValueError('No requested historical candles')
            for v in valid:
                t=v['t']
                if t in data and data[t]!=v: raise ValueError('Conflicting USD candle')
                data[t]=v
            # Incomplete windows stay eligible for recovery; never fill gaps.
            if len({v['t'] for v in valid})==(hi-lo)//60: completed.add(lo)
            else: missing.append(dict(start=lo,end=hi,reason='Missing minute buckets',received=len(valid)))
            consecutive=0; fetched+=1
        except (HTTPError,URLError,TimeoutError,ValueError,KeyError,TypeError) as e:
            missing.append(dict(start=lo,end=hi,reason=str(e)[:250]))
            consecutive+=1
            print(source,'source gap',lo,str(e)[:180],flush=True)
            if isinstance(e,HTTPError) and e.code in (401,403,418,429,451): break
            if consecutive>=3: break
        if fetched and fetched%20==0:
            checkpoint(); print(source,len(data),'minute bars saved',flush=True)
        time.sleep(.25)
    checkpoint()
    print(source,len(data),'minute bars; incomplete requests',len(missing),flush=True)
    return data,dict(bars=len(data),expected=(stop-start)//60,completed_batches=len(completed),missing=missing)

def lead_lag(a,b,start,end):
    # Descriptive fit-only cross-correlation, not proof of causal leadership.
    ra={}; rb={}
    for t in sorted(a.keys()&b.keys()):
        if not start<=t and t+60<=end: continue
        if t<start or t+60>end or t-60<start or t-60 not in a or t-60 not in b: continue
        ra[t]=math.log(a[t]['close']/a[t-60]['close'])
        rb[t]=math.log(b[t]['close']/b[t-60]['close'])
    out={}
    for lag in (-2,-1,0,1,2):
        pairs=[(v,rb[t+60*lag]) for t,v in ra.items() if t+60*lag in rb]
        if len(pairs)<60: out[str(lag)]=dict(n=len(pairs),correlation=None); continue
        x,y=np.asarray(pairs).T
        c=float(np.corrcoef(x,y)[0,1]) if np.std(x)>0 and np.std(y)>0 else None
        out[str(lag)]=dict(n=len(pairs),correlation=c if c is not None and math.isfinite(c) else None)
    return out

def compact(result):
    return {k:v for k,v in result.items() if k!='entries'}

def replay(rows,ps,days,margin,slip,screen):
    rs=list(rows); probs=list(ps)
    if len(rs)!=len(probs): raise ValueError('Probability mismatch')
    for d in days:
        rs.append(dict(ticker='day:'+str(d),observed=d*86400,settled=d*86400,horizon=0,outcome=0,target=dict(yes=.51,no=.51)))
        probs.append(.5)
    return compact(scan(rs,probs,None,slip,margin,screen))

def stats(rows,ps):
    if not rows: return None
    return dict(checkpoints=len(rows),markets=len({r['ticker'] for r in rows}),
        brier=mean((p-r['outcome'])**2 for r,p in zip(rows,ps)),
        mean_probability=mean(ps),actual_rate=mean(r['outcome'] for r in rows))

def evaluate(rows,quotes,spot,usd,archive_end,cutoff):
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    parts={'fit':[r for r in train if r['settled']<boundary and r['observed']-240<boundary],
           'calibration':[r for r in train if r['observed']-240>=boundary],
           'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    expanded,coverage,_=expand(parts,quotes,spot)
    days={k:{r['observed']//86400 for r in rs} for k,rs in parts.items()}
    sources={**usd,'composite':composite(usd['coinbase'],usd['bitstamp'])}
    ratios={g:{} for g in sources}; source_counts={g:{} for g in sources}
    for part,rs in expanded.items():
        for r in rs:
            t=r['observed']; opened=t+r['horizon']*60-900
            refs={}
            for g,data in sources.items():
                a=reference(data,spot,t,opened,r['strike'])
                if a is not None: refs[g]=a
            r['usd_refs']=refs
        for g in sources:
            selected=[r for r in rs if g in r['usd_refs']]
            count=len({r['ticker'] for r in selected})
            denom=len({r['ticker'] for r in rs})
            ratios[g][part]=min(len(selected)/len(rs),count/denom) if rs else 0.
            source_counts[g][part]=dict(checkpoints=len(selected),markets=count,fraction=ratios[g][part])
        print(part,'USD coverage', {g:source_counts[g][part] for g in sources},flush=True)
    enabled=choose_groups(ratios)
    common={k:[r for r in rs if all(g in r['usd_refs'] for g in enabled)] for k,rs in expanded.items()}
    common_coverage={k:dict(checkpoints=len(rs),markets=len({r['ticker'] for r in rs}),
        fraction=min(len(rs)/len(expanded[k]),len({r['ticker'] for r in rs})/len({r['ticker'] for r in expanded[k]})) if expanded[k] else 0.) for k,rs in common.items()}
    covered=bool(enabled) and all(common_coverage[k]['fraction']>=MIN_COVERAGE for k in ('fit','calibration','validation'))
    test_covered=bool(enabled) and common_coverage['test']['fraction']>=MIN_COVERAGE
    offsets={}; lag={}
    for g in sources:
        f={r['ticker']:r['usd_refs'][g]['basis_bps']/10000 for r in expanded['fit'] if g in r['usd_refs']}
        if f: offsets[g]=median(f.values())
        if sources[g] and parts['fit']:
            lag[g]=lead_lag(sources[g],spot,parts['fit'][0]['observed']-420,boundary)
    def pred(part,g,mode):
        rs=common[part]
        if g=='market': return [midpoint(r['target']) for r in rs]
        if g=='binance': return [probability(r['reference']['additive_distance'],r['reference']['sigma'],r['horizon']) for r in rs]
        return forecasts([dict(r,ref=r['usd_refs'][g]) for r in rs],mode,offsets[g])
    def scenarios(part,g,mode,margin,specs=SCENARIOS):
        ps=pred(part,g,mode)
        return [dict(slip=s,screen=l,**replay(common[part],ps,days[part],margin,s,l)) for s,l in specs]
    index={}; policies={}; qualified={}; diagnostics={}
    configurations=[('market','control'),('binance','anchor')]+[(g,m) for g in enabled for m in MODES]
    for g,mode in configurations:
        name=g+':'+mode
        diagnostics[name]={p:stats(common[p],pred(p,g,mode)) for p in ('fit','calibration','validation')}
        for margin in MARGINS:
            key=f'{g}:{mode}:{margin}'; index[key]=(g,mode,margin)
            c=scenarios('calibration',*index[key]); v=scenarios('validation',*index[key])
            support=covered and qualifies(c)
            policies[key]=dict(calibration=c,scenarios=v,calibration_supported=support)
            if support: qualified[key]=dict(scenarios=v)
    selected=select({k:v for k,v in qualified.items() if index[k][0] in enabled})
    control_selected=select({k:v for k,v in qualified.items() if index[k][0] not in enabled})
    results={}
    for part in ('test','extension'):
        usable=test_covered if part=='test' else common_coverage[part]['fraction']>=MIN_COVERAGE
        results[part]=dict(binance_matched=scenarios(part,'binance','anchor',.01,STRESS),
            market_matched=scenarios(part,'market','control',.01,STRESS),
            fixed_primary=scenarios(part,*index[PRIMARY],STRESS) if PRIMARY in index and usable else None,
            selected=scenarios(part,*index[selected],STRESS) if selected and usable else dict(trades=0,pnl=0.,reason='No qualifying independent policy or insufficient coverage'),
            control_selected=scenarios(part,*index[control_selected],STRESS) if control_selected and usable else None,
            no_trade=dict(trades=0,pnl=0.))
    return dict(scope='Independent USD minute-close proxies; not actual BRTI/order-book history',
        coverage=coverage,source_coverage=source_counts,common_coverage=common_coverage,enabled_sources=enabled,
        coverage_gate=covered,test_coverage_gate=test_covered,status='EVALUATED' if covered else 'INSUFFICIENT_INDEPENDENT_SOURCE_COVERAGE',
        fit_opening_offsets_bps={k:v*10000 for k,v in offsets.items()},fit_lead_lag=lag,
        policies=len(index),calibration_supported=len(qualified),selected_policy=selected,control_selected=control_selected,
        fixed_primary=PRIMARY,diagnostics=diagnostics,validation=policies,results=results)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    quotes=json.load(open('horizon_quotes.json'))
    start=(int(rows[0]['observed'])-3600)//60*60; stop=(int(rows[-1]['observed'])+360)//60*60
    spot=collect_spot(start,stop)
    resume=os.environ.get('KING_INDEX_RESUME')
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs={s:pool.submit(collect,s,start,stop,Path(resume)/(s+'_usd_minutes.json') if resume else None) for s in SOURCES}
        outputs={s:f.result() for s,f in jobs.items()}
    report=evaluate(rows,quotes,spot,{s:v[0] for s,v in outputs.items()},archive_end,cutoff)
    report['collection']={s:v[1] for s,v in outputs.items()}
    save_atomic('king_index_report.json',report)
    fields=('slip','screen','trades','pnl','roi','ci_low','missing','rejected')
    def short(s): return {k:s[k] for k in fields}
    summary={k:v for k,v in report.items() if k not in ('validation','results','collection')}
    summary['collection']={s:{k:v for k,v in d.items() if k!='missing'}|{'missing_requests':len(d['missing']),'first_errors':d['missing'][:3]} for s,d in report['collection'].items()}
    summary['validation']={k:dict(calibration_supported=v['calibration_supported'],
        calibration=[short(s) for s in v['calibration']],scenarios=[short(s) for s in v['scenarios']]) for k,v in report['validation'].items()}
    summary['results']={part:{k:[short(s) for s in v] if isinstance(v,list) else v for k,v in data.items()} for part,data in report['results'].items()}
    print(json.dumps(summary,allow_nan=False))

if __name__=='__main__': main()
