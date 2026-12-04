"""M40: empirical multi-venue settlement distributions; historical research only."""
import json,math,hashlib
from collections import defaultdict
from pathlib import Path
from statistics import mean,median
import numpy as np
from information import bars,collect_spot
from king_reference import aligned,expand,probability
from king_index import composite
from horizons import grouped_splits
from synchronized import midpoint
from king_value import scan,select
from king_late import qualifies
from paper import fee
from residual import EXPECTED_MODEL

SOURCES=('coinbase','bitstamp','composite')
MODES=('gaussian','market','pooled','volatility','momentum','joint','venue_robust','blend')
MARGINS=(.01,.03,.05)
SCENARIOS=((.01,False),(.01,True),(.03,False),(.03,True))
STRESS=tuple((s,l) for s in (.01,.03,.05) for l in (False,True))
PRIMARY='venue_robust:0.01'
MIN_PATHS=200
MIN_DAYS=7

def state(data,t,opened,strike):
    a=aligned(data,t,opened,strike)
    b=bars(data,t,30)
    if a is None or b is None: return None
    v=np.asarray([r['close'] for r in b])
    returns=np.diff(np.log(v))
    ratio=float(np.std(returns[-5:],ddof=1)/a['sigma'])
    momentum=float(np.sum(returns[-5:])/(a['sigma']*math.sqrt(5)))
    if not all(math.isfinite(x) for x in (ratio,momentum)): return None
    return dict(a,ratio=ratio,momentum=momentum)

def path_sample(data,t,h,cutoff,sigma):
    if not isinstance(h,int) or h<1 or t+h*60>=cutoff or sigma<=0: return None
    bs=bars(data,t+h*60,h+1)
    if bs is None: return None
    v=np.asarray([r['close'] for r in bs],dtype=float)
    if not np.all(np.isfinite(v)) or np.any(v<=0): return None
    # Both endpoints of the final minute, relative to the last available close.
    # h=1 correctly uses the current price as the first endpoint.
    return np.log(v[-2:]/v[0])/sigma

def group(s,mode):
    v='high' if s['ratio']>=1 else 'low'
    m='positive' if s['momentum']>=0 else 'negative'
    if mode=='pooled': return 'all'
    if mode=='volatility': return v
    if mode=='momentum': return m
    if mode=='joint': return v+':'+m
    raise ValueError('Unknown distribution group')

def bank(rows,data,cutoff):
    out=defaultdict(list); seen=set()
    for r in rows:
        t=r['observed']; h=int(r['horizon'])
        if r['settled']>=cutoff or t+h*60>=cutoff: continue
        key=(r['ticker'],h)
        if key in seen: raise ValueError('Duplicate market/horizon in fit bank')
        seen.add(key)
        s=state(data,t,t+h*60-900,r['strike'])
        if s is None: continue
        path=path_sample(data,t,h,cutoff,s['sigma'])
        if path is None: continue
        out[h].append(dict(ticker=r['ticker'],day=t//86400,state=s,path=path))
    return dict(out)

def compile_bank(b):
    out={}; diagnostics={}
    for h,rs in b.items():
        modes={}
        for mode in ('pooled','volatility','momentum','joint'):
            buckets=defaultdict(list)
            for r in rs: buckets[group(r['state'],mode)].append(r)
            for k,vs in buckets.items():
                days=len({v['day'] for v in vs})
                values=np.asarray([v['path'] for v in vs])
                # Descriptive tails in standardized endpoint log-return units,
                # not exact future arithmetic-average quantiles at a new sigma.
                last=values[:,-1]
                diagnostics[f'{h}:{mode}:{k}']=dict(markets=len(vs),days=days,
                    q01=float(np.quantile(last,.01)),q05=float(np.quantile(last,.05)),
                    median=float(np.median(last)),q95=float(np.quantile(last,.95)),q99=float(np.quantile(last,.99)),
                    supported=len(vs)>=MIN_PATHS and days>=MIN_DAYS)
                if len(vs)>=MIN_PATHS and days>=MIN_DAYS:
                    modes[mode,k]=values
        out[h]=modes
    return out,diagnostics

def empirical_probability(paths,distance,sigma,extra):
    a=np.asarray(paths,dtype=float)
    if a.ndim!=2 or a.shape[1]!=2 or not len(a) or not np.all(np.isfinite(a)) or not all(math.isfinite(x) for x in (distance,sigma,extra)) or sigma<=0 or extra<0:
        raise ValueError('Invalid empirical distribution')
    # Arithmetic average of simulated endpoints on the anchored price level.
    # logaddexp is numerically stable, and is NOT the geometric mean.
    log_average=np.logaddexp(a[:,0]*sigma,a[:,1]*sigma)-math.log(2)+distance
    if extra:
        wins=(np.count_nonzero(log_average-extra>0)+np.count_nonzero(log_average+extra>0))/2
    else: wins=np.count_nonzero(log_average>0)
    return float((wins+.5)/(len(a)+1))

def conservative(ps,market):
    if not ps or not all(math.isfinite(p) and 0<=p<=1 for p in [*ps,market]): raise ValueError('Invalid probabilities')
    # No edge unless every source agrees on its sign; smallest supported edge.
    return min(ps) if min(ps)>market else max(ps) if max(ps)<market else market

def max_price(p,qty,slip,margin):
    # Exact fee-inclusive maximum base ask on the four-decimal research grid.
    # Fee rounding can make a naive continuous/binary approximation incorrect.
    if not 0<=p<=1 or qty<1 or slip<0 or margin<0: raise ValueError('Invalid price cap')
    top=min(9999,math.floor((p-margin-slip+1e-12)*10000))
    for tick in range(top,0,-1):
        ask=tick/10000; actual=round(ask+slip,4)
        if 0<actual<1 and actual+fee(qty,actual)/qty+margin<=p+1e-12: return ask
    return 0.

def predict(r,banks,mode,usage=None):
    m=midpoint(r['target']); s=r['states']['composite']; h=int(r['horizon'])
    if mode=='market': return m
    if mode=='gaussian': return probability(s['additive_distance'],s['sigma'],h)
    def one(source,kind):
        st=r['states'][source]; lib=banks[source].get(h,{})
        a=lib.get((kind,group(st,kind)))
        if a is None:
            a=lib.get(('pooled','all'))
            if usage is not None: usage[source+':'+kind+':fallback']+=1
        if a is None:
            if usage is not None: usage[source+':'+kind+':unavailable']+=1
            return None
        return empirical_probability(a,st['additive_distance'],st['sigma'],0.)
    if mode=='venue_robust':
        ps=[one(v,'pooled') for v in SOURCES]
        return m if any(p is None for p in ps) else conservative(ps,m)
    kind='pooled' if mode=='blend' else mode
    p=one('composite',kind)
    if p is None: return m
    return (p+m)/2 if mode=='blend' else p

def replay(rows,ps,days,margin,slip,screen,price_caps=False):
    rs=list(rows); probs=list(ps)
    if len(rs)!=len(probs): raise ValueError('Prediction mismatch')
    for d in sorted(days):
        rs.append(dict(ticker='day:'+str(d),observed=d*86400,settled=d*86400,horizon=0,outcome=0,target=dict(yes=.51,no=.51)))
        probs.append(.5)
    s=scan(rs,probs,None,slip,margin,screen)
    if price_caps:
        caps=[max_price(t['conservative_probability'],t['quantity'],slip,margin) for t in s['entries']]
        s['price_caps']=dict(count=len(caps),median=median(caps) if caps else None,
            mean_headroom=mean(c-(t['price']-slip) for c,t in zip(caps,s['entries'])) if caps else None)
    return {k:v for k,v in s.items() if k!='entries'}

def match_baseline(new,old):
    if len(new)!=len(old) or any(a['trades']!=b['trades'] or abs(a['pnl']-b['pnl'])>1e-7 for a,b in zip(new,old)):
        raise ValueError('M38 composite Gaussian control reproduction mismatch')

def evaluate(rows,quotes,spot,usd,m38,archive_end,cutoff):
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    parts={'fit':[r for r in train if r['settled']<boundary and r['observed']-240<boundary],
        'calibration':[r for r in train if r['observed']-240>=boundary],
        'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    expanded,coverage,_=expand(parts,quotes,spot)
    data={**usd,'composite':composite(usd['coinbase'],usd['bitstamp'])}
    days={k:{r['observed']//86400 for r in rs} for k,rs in parts.items()}
    matched={}; matched_coverage={}
    for part,rs in expanded.items():
        vals=[]
        for r in rs:
            t=r['observed']; h=int(r['horizon']); opened=t+h*60-900
            states={source:state(d,t,opened,r['strike']) for source,d in data.items()}
            if all(s is not None for s in states.values()): vals.append(dict(r,states=states))
        matched[part]=vals
        n=len({r['ticker'] for r in vals}); expected=m38['common_coverage'][part]
        # Full source coverage was verified by M38. Fail instead of silently
        # comparing a new strategy on a different population.
        if len(vals)!=expected['checkpoints'] or n!=expected['markets']:
            raise ValueError('M38 cohort mismatch '+part)
        matched_coverage[part]=dict(checkpoints=len(vals),markets=n,fraction=len(vals)/len(rs) if rs else 0.)
        print(part,matched_coverage[part],flush=True)
    if len({r['ticker'] for r in matched['fit']}&{r['ticker'] for k in ('calibration','validation','test','extension') for r in matched[k]}):
        raise ValueError('Fit market overlap')
    compiled={}; library_stats={}
    for source,d in data.items():
        raw=bank(matched['fit'],d,boundary)
        compiled[source],library_stats[source]=compile_bank(raw)
        if any(('pooled','all') not in compiled[source].get(h,{}) for h in {int(r['horizon']) for r in matched['fit']}):
            raise ValueError('Insufficient pooled fit paths for '+source)
        print(source,'fit-only path bank', {h:len(v) for h,v in raw.items()},flush=True)
    cache={}; fallback={}
    def preds(part,mode):
        key=(part,mode)
        if key not in cache:
            from collections import Counter
            usage=Counter()
            cache[key]=[predict(r,compiled,mode,usage) for r in matched[part]]
            fallback[part+':'+mode]=dict(usage)
        return cache[key]
    def scenarios(part,mode,margin,specs=SCENARIOS,caps=False):
        ps=preds(part,mode)
        return [dict(slip=s,screen=l,**replay(matched[part],ps,days[part],margin,s,l,caps and s==.03 and not l)) for s,l in specs]
    def diagnostics(part,mode):
        ps=preds(part,mode); rs=matched[part]
        return dict(brier=mean((p-r['outcome'])**2 for p,r in zip(ps,rs)),
                    mean_probability=mean(ps),actual_rate=mean(r['outcome'] for r in rs))
    baselines={}
    for part in ('calibration','validation'):
        baseline=scenarios(part,'gaussian',.01)
        match_baseline(baseline,m38['validation']['composite:anchor:0.01']['calibration' if part=='calibration' else 'scenarios'])
        baselines[part]=baseline
    validation={}; qualified={}; index={}
    for mode in MODES:
        for margin in MARGINS:
            key=f'{mode}:{margin}'; index[key]=(mode,margin)
            cal=scenarios('calibration',mode,margin); val=scenarios('validation',mode,margin)
            support=qualifies(cal)
            validation[key]=dict(calibration=cal,scenarios=val,calibration_supported=support)
            if support: qualified[key]=dict(scenarios=val)
    selected=select({k:v for k,v in qualified.items() if index[k][0] not in ('gaussian','market')})
    control_selected=select({k:v for k,v in qualified.items() if index[k][0] in ('gaussian','market')})
    results={}
    for part in ('test','extension'):
        base=scenarios(part,'gaussian',.01,STRESS)
        match_baseline(base,m38['results'][part]['fixed_primary'])
        results[part]=dict(m38_gaussian=base,market=scenarios(part,'market',.01,STRESS),
            fixed_primary=scenarios(part,*index[PRIMARY],STRESS,True),
            pooled_control=scenarios(part,'pooled',.01,STRESS),
            selected=scenarios(part,*index[selected],STRESS,True) if selected else dict(trades=0,pnl=0.,reason='No qualifying empirical policy'),
            control_selected=scenarios(part,*index[control_selected],STRESS) if control_selected else None,
            no_trade=dict(trades=0,pnl=0.))
    return dict(scope='Fit-only standardized empirical USD settlement-window endpoint paths; not official BRTI or fills',
        coverage=coverage,matched_coverage=matched_coverage,fit_cutoff=boundary,library=library_stats,
        policies=len(index),calibration_supported=len(qualified),selected_policy=selected,control_selected=control_selected,
        fixed_primary=PRIMARY,diagnostics={m:{p:diagnostics(p,m) for p in ('calibration','validation')} for m in MODES},
        fallback_counts=fallback,validation=validation,results=results)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    quotes=json.load(open('horizon_quotes.json'))
    m38=json.load(open('m38-input/king_index_report.json'))
    usd={}
    for source in ('coinbase','bitstamp'):
        raw=json.load(open('m38-input/'+source+'_usd_minutes.json'))
        if raw['source']!=source: raise ValueError('Wrong independent source archive')
        usd[source]={int(k):v for k,v in raw['data'].items()}
    spot=collect_spot(int(rows[0]['observed'])-3600,int(rows[-1]['observed'])+360)
    report=evaluate(rows,quotes,spot,usd,m38,archive_end,cutoff)
    Path('king_distribution_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    fields=('slip','screen','trades','pnl','roi','ci_low','missing','rejected','price_caps')
    def short(s): return {k:s[k] for k in fields if k in s}
    summary={k:v for k,v in report.items() if k not in ('validation','results','library')}
    summary['library']={source:{k:v for k,v in d.items() if ':pooled:' in k} for source,d in report['library'].items()}
    summary['validation']={k:dict(calibration_supported=v['calibration_supported'],
        calibration=[short(s) for s in v['calibration']],scenarios=[short(s) for s in v['scenarios']]) for k,v in report['validation'].items()}
    summary['results']={part:{k:[short(s) for s in v] if isinstance(v,list) else v for k,v in data.items()} for part,data in report['results'].items()}
    print(json.dumps(summary,allow_nan=False))

if __name__=='__main__': main()
