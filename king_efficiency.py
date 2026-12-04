"""M41: market-implied pricing bias and fee-adjusted efficiency audit."""
import json,math,hashlib
from collections import defaultdict,Counter
from pathlib import Path
from statistics import mean
import numpy as np
from king_reference import expand,aligned,probability
from king_index import composite
from king_distribution import max_price,match_baseline
from information import collect_spot
from horizons import grouped_splits
from synchronized import midpoint
from king_value import scan,select
from king_late import qualifies
from structural import paired_ci
from paper import fee
from residual import EXPECTED_MODEL

MODES=('market','logistic','isotonic','context','price_mean','price_lower','horizon_mean','horizon_lower')
MARGINS=(.01,.03,.05)
SCENARIOS=((.01,False),(.01,True),(.03,False),(.03,True))
STRESS=tuple((s,l) for s in (.01,.03,.05) for l in (False,True))
PRIMARY='horizon_lower:0.01'
MIN_MARKETS=60
MIN_DAYS=7

def oriented(r,role):
    p=midpoint(r['target'])
    if not 0<p<1: raise ValueError('Invalid market midpoint')
    favorite='yes' if p>=.5 else 'no'
    if role=='favorite': side=favorite
    elif role=='longshot': side='no' if favorite=='yes' else 'yes'
    elif role in ('yes','no'): side=role
    else: raise ValueError('Unknown orientation')
    return dict(side=side,prob=p if side=='yes' else 1-p,
                won=int(bool(r['outcome'])==(side=='yes')),ask=r['target'][side])

def price_bucket(p):
    if not 0<=p<=1: raise ValueError('Invalid probability')
    return min(9,int(math.floor(p*10+1e-9)))

def horizon_bucket(h):
    return 'early' if h>=8 else 'middle' if h>=5 else 'late'

def bucket(r,role,kind):
    p=price_bucket(oriented(r,role)['prob'])
    if kind=='price': return str(p)
    if kind=='horizon': return str(p)+':'+horizon_bucket(r['horizon'])
    raise ValueError('Unknown bucket')

def grouped_residuals(rows,role,kind):
    # Aggregate repeats within each market/bucket before day-block resampling.
    groups=defaultdict(lambda:defaultdict(list))
    for r in rows:
        e=oriented(r,role); p=e['prob']; y=e['won']; a=e['ask']
        cost=round(a+.03,4)
        net=y-cost-fee(10,cost)/10 if 0<cost<1 else None
        groups[bucket(r,role,kind)][r['ticker']].append((r['observed'],p,y,a,net))
    result={}
    for k,markets in groups.items():
        rs=[]; residuals=[]; probs=[]; outcomes=[]; asks=[]; netrows=[]; nets=[]
        for vs in markets.values():
            t=min(v[0] for v in vs); p=mean(v[1] for v in vs); y=mean(v[2] for v in vs)
            rs.append(dict(observed=t)); residuals.append(y-p); probs.append(p); outcomes.append(y); asks.append(mean(v[3] for v in vs))
            valid=[v[4] for v in vs if v[4] is not None]
            if valid: netrows.append(dict(observed=t)); nets.append(mean(valid))
        ci=paired_ci(rs,residuals); actual=mean(outcomes)
        result[k]=dict(markets=len(rs),checkpoints=sum(map(len,markets.values())),
            mean_probability=mean(probs),actual_rate=actual,mean_ask=mean(asks),**ci,
            supported=len(rs)>=MIN_MARKETS and ci['days']>=MIN_DAYS,
            net_at_3c=paired_ci(netrows,nets) if nets else None,
            break_even_base_ask=max_price(actual,10,.03,0.))
    return result

def corrected(p,s,mode):
    if mode not in ('mean','lower'): raise ValueError('Unknown correction')
    if s is None or not s['supported']: return p
    if mode=='mean': adjustment=s['mean']
    else: adjustment=s['low'] if s['low']>0 else s['high'] if s['high']<0 else 0.
    return max(.001,min(.999,p+adjustment*s['markets']/(s['markets']+100)))

def design(r,mode):
    if mode not in ('logistic','context'): raise ValueError('Unknown feature set')
    # Orientation is determined by the current observable market price.
    p=midpoint(r['target']); side=1 if p>=.5 else -1
    f=p if side==1 else 1-p; f=max(.001,min(.999,f))
    x=[math.log(f/(1-f))]
    if mode=='context':
        spread=r['target']['yes']+r['target']['no']-1
        change=side*(p-midpoint(r['early']))
        h=r['horizon']/12
        x += [side,spread,change,h,x[0]*h,change*h]
    return x

def fit_models(rows,cutoff):
    from sklearn.linear_model import LogisticRegression
    from sklearn.isotonic import IsotonicRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    if not rows or any(r['settled']>=cutoff or r['observed']>=cutoff for r in rows):
        raise ValueError('Fit embargo violation')
    keys=[(r['ticker'],r['observed']) for r in rows]
    if len(set(keys))!=len(keys): raise ValueError('Duplicate fit checkpoint')
    counts=Counter(r['ticker'] for r in rows)
    weights=np.array([1/counts[r['ticker']] for r in rows])
    es=[oriented(r,'favorite') for r in rows]
    y=[e['won'] for e in es]
    if min(sum(y),len(y)-sum(y))<10 or len(counts)<100: raise ValueError('Insufficient fit support')
    models={}
    for mode in ('logistic','context'):
        model=make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=1000))
        model.fit([design(r,mode) for r in rows],y,logisticregression__sample_weight=weights)
        models[mode]=model
    models['isotonic']=IsotonicRegression(y_min=.001,y_max=.999,out_of_bounds='clip').fit(
        [e['prob'] for e in es],y,sample_weight=weights)
    return models

def predict(r,mode,models,tables):
    p=midpoint(r['target'])
    if mode=='market': return p
    if mode=='gaussian':
        a=r['usd_reference']; return probability(a['additive_distance'],a['sigma'],r['horizon'])
    e=oriented(r,'favorite'); f=e['prob']
    if mode in ('logistic','context'):
        v=float(models[mode].predict_proba([design(r,mode)])[0,1])
    elif mode=='isotonic':
        v=float(models[mode].predict([f])[0])
    else:
        kind,stat=mode.split('_')
        v=corrected(f,tables[kind].get(bucket(r,'favorite',kind)),stat)
    return v if e['side']=='yes' else 1-v

def forecasts(rows,mode,models,tables):
    # Vectorize model predictions for the full multi-horizon archive.
    if not rows: return []
    if mode in ('logistic','context','isotonic'):
        es=[oriented(r,'favorite') for r in rows]
        ps=(models[mode].predict([e['prob'] for e in es]) if mode=='isotonic' else
            models[mode].predict_proba([design(r,mode) for r in rows])[:,1])
        return [float(p) if e['side']=='yes' else 1-float(p) for p,e in zip(ps,es)]
    return [predict(r,mode,models,tables) for r in rows]

def replay(rows,ps,days,margin,slip,screen):
    rs=list(rows); probs=list(ps)
    if len(rs)!=len(probs): raise ValueError('Prediction mismatch')
    for d in sorted(days):
        rs.append(dict(ticker='day:'+str(d),observed=d*86400,settled=d*86400,horizon=0,
            outcome=0,target=dict(yes=.51,no=.51)))
        probs.append(.5)
    result=scan(rs,probs,None,slip,margin,screen)
    result['traded_days']=len({e['observed']//86400 for e in result['entries']})
    return {k:v for k,v in result.items() if k!='entries'}

def evaluate(rows,quotes,spot,usd,m38,archive_end,cutoff):
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    parts={'fit':[r for r in train if r['settled']<boundary and r['observed']-240<boundary],
        'calibration':[r for r in train if r['observed']-240>=boundary],
        'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    expanded,coverage,_=expand(parts,quotes,spot)
    data=composite(usd['coinbase'],usd['bitstamp'])
    days={k:{r['observed']//86400 for r in rs} for k,rs in parts.items()}
    matched={}; seen=set(); matched_coverage={}
    for part,rs in expanded.items():
        vals=[]
        for r in rs:
            t=r['observed']; opened=t+r['horizon']*60-900
            a=aligned(data,t,opened,r['strike'])
            if a is not None: vals.append(dict(r,usd_reference=a))
        ids={r['ticker'] for r in vals}
        if seen&ids: raise ValueError('Overlapping market partitions')
        seen.update(ids)
        expected=m38['common_coverage'][part]
        if len(vals)!=expected['checkpoints'] or len(ids)!=expected['markets']:
            raise ValueError('M38 matched cohort mismatch '+part)
        matched[part]=vals
        matched_coverage[part]=dict(checkpoints=len(vals),markets=len(ids),fraction=len(vals)/len(rs) if rs else 0.)
        print(part,matched_coverage[part],flush=True)
    fit=matched['fit']; models=fit_models(fit,boundary)
    # All fitted corrections are frozen before calibration and test.
    audit={p:{role:{kind:grouped_residuals(matched[p],role,kind) for kind in ('price','horizon')}
        for role in ('favorite','longshot','yes','no')} for p in ('fit','calibration','validation')}
    tables=audit['fit']['favorite']
    cache={}
    def preds(part,mode):
        if (part,mode) not in cache: cache[part,mode]=forecasts(matched[part],mode,models,tables)
        return cache[part,mode]
    def scenarios(part,mode,margin,specs=SCENARIOS):
        ps=preds(part,mode)
        return [dict(slip=s,screen=l,**replay(matched[part],ps,days[part],margin,s,l)) for s,l in specs]
    def metrics(part,mode):
        ps=preds(part,mode); rs=matched[part]
        if not rs: return None
        counts=Counter(r['ticker'] for r in rs)
        w=np.array([1/counts[r['ticker']] for r in rs])
        err=np.array([(p-r['outcome'])**2 for p,r in zip(ps,rs)])
        return dict(brier=float(np.mean(err)),market_weighted_brier=float(np.average(err,weights=w)),
            mean_probability=mean(ps),actual_rate=mean(r['outcome'] for r in rs))
    baselines={}
    for part in ('calibration','validation'):
        base=scenarios(part,'gaussian',.01)
        match_baseline(base,m38['validation']['composite:anchor:0.01']['calibration' if part=='calibration' else 'scenarios'])
        baselines[part]=base
    validation={}; eligible={}; index={}
    for mode in (*MODES,'gaussian'):
        for margin in MARGINS:
            key=f'{mode}:{margin}'; index[key]=(mode,margin)
            c=scenarios('calibration',mode,margin); v=scenarios('validation',mode,margin)
            support=qualifies(c)
            validation[key]=dict(calibration=c,scenarios=v,calibration_supported=support)
            if support: eligible[key]=dict(scenarios=v)
    selected=select({k:v for k,v in eligible.items() if index[k][0] not in ('market','gaussian')})
    control_selected=select({k:v for k,v in eligible.items() if index[k][0] in ('market','gaussian')})
    results={}
    for part in ('test','extension'):
        base=scenarios(part,'gaussian',.01,STRESS)
        match_baseline(base,m38['results'][part]['fixed_primary'])
        results[part]=dict(m38_gaussian=base,market=scenarios(part,'market',.01,STRESS),
            fixed_primary=scenarios(part,*index[PRIMARY],STRESS),
            price_only=scenarios(part,'price_lower',.01,STRESS),
            selected=scenarios(part,*index[selected],STRESS) if selected else dict(trades=0,pnl=0.,reason='No qualifying market-pricing correction'),
            control_selected=scenarios(part,*index[control_selected],STRESS) if control_selected else None,
            no_trade=dict(trades=0,pnl=0.))
    return dict(scope='Exploratory market-price calibration and efficiency audit; historical candle execution proxies only',
        coverage=coverage,matched_coverage=matched_coverage,fit_cutoff=boundary,policies=len(index),
        calibration_supported=len(eligible),selected_policy=selected,control_selected=control_selected,fixed_primary=PRIMARY,
        audit=audit,diagnostics={m:{p:metrics(p,m) for p in ('calibration','validation')} for m in (*MODES,'gaussian')},
        baselines=baselines,validation=validation,results=results)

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
    Path('king_efficiency_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    fields=('slip','screen','trades','pnl','roi','ci_low','missing','rejected','traded_days')
    def short(s): return {k:s[k] for k in fields if k in s}
    summary={k:v for k,v in report.items() if k not in ('audit','validation','results','baselines')}
    summary['audit']={p:{role:{k:{j:v[j] for j in ('markets','mean_probability','actual_rate','mean','low','high','supported','break_even_base_ask','net_at_3c')} for k,v in d[role]['price'].items()} for role in ('favorite','longshot')} for p,d in report['audit'].items()}
    summary['validation']={k:dict(calibration_supported=v['calibration_supported'],
        calibration=[short(s) for s in v['calibration']],scenarios=[short(s) for s in v['scenarios']]) for k,v in report['validation'].items()}
    summary['results']={part:{k:[short(s) for s in v] if isinstance(v,list) else v for k,v in data.items()} for part,data in report['results'].items()}
    print(json.dumps(summary,allow_nan=False))

if __name__=='__main__': main()
