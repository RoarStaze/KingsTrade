"""M39: latency-sensitive value research with public print proxies; no orders."""
import json,math,hashlib
from pathlib import Path
from statistics import mean
from collections import Counter
from king_execution import ResumeWindows,reconstruct
from king_dynamic import delayed_event,side_price,execution_screen,delayed_row,simulate
from king_reference import aligned,probability
from king_index import composite
from information import collect_spot,bars
from horizons import grouped_splits
from integrity import window
from king_value import scan,select
from king_late import qualifies
from structural import paired_ci
from residual import EXPECTED_MODEL

DELAY=15
ROUTES=('taker','maker')
MODES=('raw','base','response','response_usd')
MARGINS=(.01,.03,.05)
SCENARIOS=((.01,1),(.01,5),(.03,1),(.03,5))
STRESS=tuple((s,l) for s in (.01,.03,.05) for l in (1,3,5,10))
PRIMARY='taker:response:0.01'
MAKER_PRIMARY='maker:response:0.01'

def past_price(trades,side,aggressor,t,lookback=5):
    eligible=[r for r in trades if r['side']==aggressor and t-lookback<=r['t']<t-1]
    if not eligible: return None
    ts=max(r['t'] for r in eligible)
    same=[r for r in eligible if r['t']==ts]
    p=sum(side_price(r,side)*r['qty'] for r in same)/sum(r['qty'] for r in same)
    return p if 0<p<1 else None

def response_features(e,trades):
    t=e['observed']; s=e['side']; other='no' if s=='yes' else 'yes'
    # Compare causal recent aggressive-buy prices at separated observation times.
    older=[past_price(trades,s,s,t-d,10) for d in (5,15,30)]
    changes=[]
    for p in older:
        changes.extend([e['ask']-p if p is not None else 0.,float(p is not None)])
    bid=past_price(trades,s,other,t)
    f=e['features']
    return changes+[e['ask']-bid if bid is not None else 0.,float(bid is not None),
        e['probability']-e['original_probability'],e['ask']-e['original_ask']]+f['spot']+f['prints']

def print_support(trades,side,t,latency,route,limit,minimum_volume):
    if latency<1 or route not in ROUTES: raise ValueError('Invalid execution scenario')
    eligible=[r for r in trades if t+latency<=r['t']<t+latency+5]
    if route=='taker':
        buys=[r for r in eligible if r['side']==side]
        if not buys: return None
        ts=min(r['t'] for r in buys)
        return max(side_price(r,side) for r in buys if r['t']==ts)
    # Opposite aggressor prints strictly through the proposed bid are only
    # evidence of price traversal; volume is not our queue allocation.
    sells=[r for r in eligible if r['side']!=side and side_price(r,side)<limit-1e-9]
    if not sells or sum(r['qty'] for r in sells)<minimum_volume: return None
    return max(side_price(r,side) for r in sells)

def limit_row(e,limit,support,slip,route):
    side=e['side']; other='no' if side=='yes' else 'yes'
    if route not in ROUTES or not 0<limit<1: raise ValueError('Invalid limit proxy')
    # Charge price reserve in both routes. Passive price support must be at
    # the original bid, NOT at the more generous cost-reserve-adjusted limit.
    worst=None if support is None else support+(slip if route=='maker' else 0.)
    return dict(ticker=e['ticker'],observed=e['observed'],horizon=e['horizon'],settled=e['settled'],
        outcome=e['won'] if side=='yes' else 1-e['won'],
        target={side:limit,other:1-limit},
        next=None if worst is None else {side+'_worst':worst,other+'_worst':1.})

def valuation(p,limit):
    if not math.isfinite(p) or not 0<=p<=1: raise ValueError('Invalid fair value')
    return max(limit,p)

def design(e,mode):
    def logit(p):
        p=max(.001,min(.999,p)); return math.log(p/(1-p))
    x=[logit(e['ask']),logit(e['probability'])-logit(e['ask']),e['horizon']]
    if mode in ('response','response_usd'): x+=e['response']
    if mode=='response_usd': x+=e['usd_context']
    return x

def fit_models(es):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    y=[e['won'] for e in es]
    if len(y)<60 or len({e['observed']//86400 for e in es})<7 or min(sum(y),len(y)-sum(y))<10: return {}
    return {m:make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=1000)).fit([design(e,m) for e in es],y)
            for m in MODES if m!='raw'}

def match_baseline(new,old):
    if len(new)!=len(old) or any(a['trades']!=b['trades'] or abs(a['pnl']-b['pnl'])>1e-7 for a,b in zip(new,old)):
        raise ValueError('M36 baseline reproduction mismatch')

def cohort(prior,m36,rows,quotes,spot,usd,archive_end,cutoff,cache_path):
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    parts={'fit':[r for r in train if r['settled']<boundary and r['observed']-240<boundary],
           'calibration':[r for r in train if r['observed']-240>=boundary],
           'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    keys=[(part,e['ticker'],e['observed']) for part in parts for e in prior['diagnostic'][part]['0.03']['records']]
    out={k:[] for k in parts}; full={k:[] for k in parts}; days={}; coverage={}
    both=composite(usd['coinbase'],usd['bitstamp'])
    with ResumeWindows(cache_path,keys) as cache:
        for part,rs in parts.items():
            lookup={r['ticker']:r for r in rs}; days[part]={r['observed']//86400 for r in rs}
            es=prior['diagnostic'][part]['0.03']['records']; counts=Counter()
            for e in es:
                r=lookup[e['ticker']]; t=int(e['observed'])
                if t!=int(r['observed'])+480-e['horizon']*60: raise ValueError('Frozen timestamp mismatch')
                w=window(quotes.get(e['ticker'],[]),t)
                q=reconstruct(e,r['settled'],w['next'] if w else None)
                if q['outcome']!=r['outcome']: raise ValueError('Frozen settlement mismatch')
                old=cache.take((part,e['ticker'],e['observed']))
                if old is None: continue
                opened=int(r['observed'])-420
                a=aligned(spot,t,opened,r['strike']); b=bars(spot,t,1)
                if a is None or b is None: raise ValueError('Missing original reference')
                a.update(spot_close=b[-1]['close'],strike=r['strike'])
                p=probability(a['additive_distance'],a['sigma'],e['horizon'])
                if abs((p if e['side']=='yes' else 1-p)-e['probability'])>1e-9: raise ValueError('M34 probability mismatch')
                counts['complete']+=1
                k=old['trades']; u=delayed_event(e,a,old['seconds'],k,DELAY)
                if u is None: continue
                u['settled']=r['settled']; s=u['side']; other='no' if s=='yes' else 'yes'
                if u['observed']>=u['settled']: raise ValueError('Decision after settlement')
                full[part].append((u,delayed_row(u,r['settled'],execution_screen(k,s,u['observed'])),e,q))
                counts['delayed']+=1
                # M38 USD context is measured at the ORIGINAL minute boundary,
                # not a fabricated 15-second USD quote or a forward-filled close.
                refs=[aligned(v,t,opened,r['strike']) for v in (usd['coinbase'],usd['bitstamp'],both)]
                if any(v is None for v in refs): continue
                c,d,z=refs; sign=1 if s=='yes' else -1
                p_usd=probability(z['additive_distance'],z['sigma'],e['horizon'])
                u['usd_context']=[p_usd if s=='yes' else 1-p_usd,
                    sign*10000*(c['raw_distance']-d['raw_distance']),
                    sign*10000*(z['ratio_distance']-a['ratio_distance'])]
                counts['usd']+=1
                bid=past_price(k,s,other,u['observed'])
                if bid is None or bid>=u['ask']-1e-9: continue
                u['bid']=bid; u['response']=response_features(u,k)
                # Precompute public-price support separately from model features.
                u['support']={}
                for latency in (1,3,5,10):
                    u['support'][latency]=dict(taker=print_support(k,s,u['observed'],latency,'taker',u['ask'],0),
                        maker=print_support(k,s,u['observed'],latency,'maker',bid,10),
                        maker50=print_support(k,s,u['observed'],latency,'maker',bid,50))
                out[part].append(u); counts['matched']+=1
            expected=m36['coverage'][part]
            if counts['complete']!=expected['complete'] or counts['delayed']!=expected['eligible_by_delay'][str(DELAY)]:
                raise ValueError('M36 cohort reproduction mismatch')
            coverage[part]=dict(events=len(es),**dict(counts),fraction=counts['matched']/len(es) if es else 0.)
            print(part,coverage[part],flush=True)
        cache.finish()
        if cache.truncated: raise ValueError('Completed archive is truncated')
    return out,full,days,coverage

def replay(es,days,ps,route,margin,slip,latency,volume=10):
    if len(es)!=len(ps): raise ValueError('Probability mismatch')
    rs=[]; probs=[]
    for d in sorted(days):
        rs.append(dict(ticker='day:'+str(d),observed=d*86400,settled=d*86400,horizon=0,
            outcome=0,target=dict(yes=.51,no=.51)))
        probs.append(.5)
    for e,p in zip(es,ps):
        limit=e['ask'] if route=='taker' else e['bid']
        support=None if latency is None else e['support'][latency]['maker50' if route=='maker' and volume==50 else route]
        r=limit_row(e,limit,support,slip,route); p=valuation(p,limit)
        rs.append(r); probs.append(p if e['side']=='yes' else 1-p)
    result=scan(rs,probs,None,slip,margin,latency is not None)
    result['traded_days']=len({r['observed']//86400 for r in result['entries']})
    return {k:v for k,v in result.items() if k!='entries'}

def diagnostics(es):
    # Descriptive paired observations, no actual quote or fill claims.
    if not es: return dict(markets=0)
    out=dict(markets=len(es),mean_bid_discount=mean(e['ask']-e['bid'] for e in es),
        spot_move_bps=mean(e['features']['spot'][1] for e in es),mean_fair_value_change=mean(e['probability']-e['original_probability'] for e in es),
        mean_buy_print_change=mean(e['ask']-e['original_ask'] for e in es))
    for latency in (1,3,5,10):
        key=str(latency); vals=[(e,e['support'][latency]['taker']) for e in es if e['support'][latency]['taker'] is not None]
        out[key]=dict(taker_observed=len(vals),maker10_supported=sum(e['support'][latency]['maker'] is not None for e in es),
            maker50_supported=sum(e['support'][latency]['maker50'] is not None for e in es),
            taker_markout=paired_ci([e for e,p in vals],[p-e['ask'] for e,p in vals]) if vals else None)
    return out

def evaluate(prior,m36,rows,quotes,spot,usd,archive_end,cutoff,cache_path):
    es,full,days,coverage=cohort(prior,m36,rows,quotes,spot,usd,archive_end,cutoff,cache_path)
    covered=all(coverage[k]['fraction']>=.8 for k in ('fit','calibration','validation'))
    models=fit_models(es['fit'])
    modes=['raw']+list(models)
    def preds(part,mode):
        return [e['probability'] if mode=='raw' else float(models[mode].predict_proba([design(e,mode)])[0,1]) for e in es[part]]
    pred_cache={(part,mode):preds(part,mode) for part in es for mode in modes}
    def scenarios(part,route,mode,margin,specs=SCENARIOS,volume=10):
        return [dict(slip=s,latency=l,volume_threshold=volume,**replay(es[part],days[part],pred_cache[part,mode],route,margin,s,l,volume)) for s,l in specs]
    base={}
    for part in ('calibration','validation','test','extension'):
        specs=((.01,False),(.01,True),(.03,False),(.03,True)) if part in ('calibration','validation') else tuple((s,l) for s in (.01,.03,.05) for l in (False,True))
        base[part]=[dict(slip=s,screen=l,**simulate(full[part],days[part],'raw',None,.01,s,l)) for s,l in specs]
        old=m36['validation']['15:raw:0.01']['calibration' if part=='calibration' else 'scenarios'] if part in ('calibration','validation') else m36['results'][part]['primary_15s']
        match_baseline(base[part],old)
    validation={}; qualified={}; index={}
    for route in ROUTES:
        for mode in modes:
            for margin in MARGINS:
                key=f'{route}:{mode}:{margin}'; args=(route,mode,margin); index[key]=args
                c=scenarios('calibration',*args); v=scenarios('validation',*args)
                support=covered and qualifies(c)
                validation[key]=dict(calibration=c,scenarios=v,calibration_supported=support)
                if support: qualified[key]=dict(scenarios=v)
    selected=select(qualified)
    results={}
    for part in ('test','extension'):
        usable=coverage[part]['fraction']>=.8
        def diagnostic(key,specs=STRESS,volume=10):
            return scenarios(part,*index[key],specs,volume) if key in index and usable else None
        results[part]=dict(m36_full=base[part],
            matched_raw_taker=scenarios(part,'taker','raw',.01,STRESS),
            matched_raw_taker_no_screen=scenarios(part,'taker','raw',.01,tuple((s,None) for s in (.01,.03,.05))),
            fixed_taker=diagnostic(PRIMARY),fixed_maker=diagnostic(MAKER_PRIMARY),
            fixed_maker50=diagnostic(MAKER_PRIMARY,STRESS,50),
            selected=diagnostic(selected) if selected else dict(trades=0,pnl=0.,reason='No qualifying policy'),
            no_trade=dict(trades=0,pnl=0.))
    return dict(scope='Public trade price response; hypothetical entry costs and print support, not actual maker/taker fills',
        coverage=coverage,coverage_gate=covered,test_coverage_gate=coverage['test']['fraction']>=.8,
        modes=modes,policies=len(index),calibration_supported=len(qualified),selected_policy=selected,
        fixed_primary=PRIMARY,fixed_maker=MAKER_PRIMARY,
        diagnostics={k:diagnostics(es[k]) for k in ('fit','calibration','validation')},
        validation=validation,results=results)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    quotes=json.load(open('horizon_quotes.json'))
    prior=json.load(open('m34-input/king_late_report.json'))
    m36=json.load(open('m36-input/king_dynamic_report.json'))
    usd={}
    for source in ('coinbase','bitstamp'):
        raw=json.load(open('m38-input/'+source+'_usd_minutes.json'))
        if raw['source']!=source: raise ValueError('Wrong USD archive')
        usd[source]={int(k):v for k,v in raw['data'].items()}
    spot=collect_spot(int(rows[0]['observed'])-3600,int(rows[-1]['observed'])+360)
    report=evaluate(prior,m36,rows,quotes,spot,usd,archive_end,cutoff,'m36-input/king_dynamic_windows.jsonl.gz')
    Path('king_microvalue_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    fields=('slip','latency','screen','volume_threshold','trades','pnl','roi','ci_low','missing','rejected')
    def short(s): return {k:s[k] for k in fields if k in s}
    summary={k:v for k,v in report.items() if k not in ('validation','results')}
    summary['validation']={k:dict(calibration_supported=v['calibration_supported'],
        calibration=[short(s) for s in v['calibration']],scenarios=[short(s) for s in v['scenarios']]) for k,v in report['validation'].items()}
    summary['results']={part:{k:[short(s) for s in v] if isinstance(v,list) else v for k,v in data.items()} for part,data in report['results'].items()}
    print(json.dumps(summary,allow_nan=False))

if __name__=='__main__': main()
