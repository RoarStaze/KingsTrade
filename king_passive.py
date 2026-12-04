"""M42: price-capped passive acquisition and adverse-selection diagnostics; no orders."""
import json,math,hashlib
from pathlib import Path
from collections import defaultdict
from statistics import mean
from functools import lru_cache
from paper import fee
from king_distribution import max_price,match_baseline
from king_efficiency import oriented,corrected,price_bucket,forecasts,replay as aggressive_replay
from king_reference import expand,aligned
from king_index import composite
from king_value import entry,select
from king_late import qualifies
from information import collect_spot
from horizons import grouped_splits
from synchronized import midpoint
from structural import paired_ci
from residual import EXPECTED_MODEL

MODES=('market','price_mean','price_lower','horizon_lower','fav60')
ROUTES=('aggressive','bid','improve')
MARGINS=(.01,.03,.05)
SCENARIOS=((.01,False),(.01,True),(.03,False),(.03,True))
STRESS=tuple((s,b) for s in (0.,.01,.03,.05) for b in (False,True))
PRIMARY='fav60:bid:0.01'

def quote_support(candles,t):
    cs=[c for c in candles if c['end_period_ts']==t+60]
    if len(cs)>1: raise ValueError('Duplicate next quote candle')
    if not cs: return None
    try:
        b,a=cs[0]['yes_bid'],cs[0]['yes_ask']
        bl,bh,bc=[float(b[k+'_dollars']) for k in ('low','high','close')]
        al,ah,ac=[float(a[k+'_dollars']) for k in ('low','high','close')]
        if not (0<=bl<=bc<=bh<=1 and 0<=al<=ac<=ah<=1 and bc<=ac): return None
        return dict(yes=dict(low=al,high=ah),no=dict(low=round(1-bh,4),high=round(1-bl,4)))
    except (KeyError,ValueError,TypeError): return None

def supported(q,t,kind):
    if kind not in ('through','worst'): raise ValueError('Unknown support screen')
    if q is None or t['side'] not in q: return None
    value=q[t['side']]['low' if kind=='through' else 'high']
    return value<t['limit']-1e-9

@lru_cache(maxsize=100000)
def grid_cap(p,n,slip,margin):
    # Exact cent-grid passive cap. The stress reserve is a cost, not permission
    # to increase the posted price used in the quote screen.
    upper=min(99,math.floor((p-slip-margin+1e-10)*100))
    for cents in range(upper,0,-1):
        a=cents/100; price=round(a+slip,4)
        if 0<price<1 and p-price-fee(n,price)/n>=margin-1e-10: return a
    return 0.

def passive_entry(r,p,balance,slip,margin,route,only_side=None):
    if route not in ('bid','improve'): raise ValueError('Unknown passive route')
    if not math.isfinite(p) or not 0<=p<=1 or not math.isfinite(balance) or balance<=0: return None
    options=[]
    for side,prob in [('yes',p),('no',1-p)]:
        if only_side is not None and side!=only_side: continue
        other='no' if side=='yes' else 'yes'
        ask=r['target'][side]; bid=round(1-r['target'][other],4)
        if not 0<bid<=ask<1: continue
        # A cent-grid resting limit must remain strictly below current ask.
        ceiling=min(bid+(.01 if route=='improve' else 0.),ask-.01)
        ceiling=math.floor((ceiling+1e-10)*100)/100
        if ceiling<=0: continue
        for n in range(10,0,-1):
            limit=min(ceiling,grid_cap(prob,n,slip,margin))
            if limit<=0: continue
            price=round(limit+slip,4)
            f=fee(n,price); cost=n*price+f; unit=cost/n; edge=prob-unit
            if unit>=1 or edge<margin-1e-10: continue
            budget=balance*min(.02,.25*edge/(1-unit))
            if cost<=budget and cost<=balance:
                options.append(dict(side=side,limit=limit,price=price,quantity=n,fee=f,cost=cost,edge=edge,
                    probability=prob,ask=ask,bid=bid)); break
    return max(options,key=lambda x:(x['edge'],x['side']),default=None)

def focused_probability(r,tables):
    p=midpoint(r['target']); e=oriented(r,'favorite'); f=e['prob']
    if price_bucket(f)!=6: return p,None
    s=tables['price'].get('6')
    if not s or not s['supported'] or s['mean']<=0: return p,None
    v=corrected(f,s,'mean')
    return (v if e['side']=='yes' else 1-v),e['side']

def replay(rows,ps,days,route,slip,margin,kind,sides=None):
    if len(rows)!=len(ps) or (sides is not None and len(sides)!=len(rows)): raise ValueError('Prediction mismatch')
    if route not in ROUTES: raise ValueError('Unknown route')
    if sides is None: sides=[None]*len(rows)
    daily=defaultdict(float,{int(d):0. for d in days})
    used=set(); available=-math.inf; balance=peak=2000.; dd=0.
    proposed=missing=rejected=0; entries=[]; proposals=[]
    for r,p,only in sorted(zip(rows,ps,sides),key=lambda v:(v[0]['observed'],v[0]['ticker'])):
        day=int(r['observed']//86400); daily[day]+=0.
        if r['ticker'] in used or r['observed']<=available or only=='skip': continue
        if route=='aggressive':
            penalties=None if only is None else {only:0.}
            t=entry(r,p,0.,balance,slip,margin,penalties)
            if t is not None:
                t=dict(t,limit=r['target'][t['side']],ask=r['target'][t['side']],
                    probability=t['conservative_probability'])
        else: t=passive_entry(r,p,balance,slip,margin,route,only)
        if t is None: continue
        used.add(r['ticker']); proposed+=1
        if route=='aggressive':
            q=r.get('next')
            ok=True if kind=='immediate' else None if q is None else q[t['side']+'_worst']<=t['price']+1e-9
        else: ok=supported(r.get('passive_next'),t,kind)
        won=int(bool(r['outcome'])==(t['side']=='yes'))
        hypothetical=t['quantity']*won-t['cost']
        proposals.append(dict(observed=r['observed'],won=won,probability=t['probability'],support=ok,
            pnl_per_contract=hypothetical/t['quantity'],discount=t['ask']-t['limit'],
            price=t['price'],limit=t['limit']))
        if ok is None: missing+=1
        elif not ok: rejected+=1
        if not ok:
            # A resting order is reserved for its entire one-minute lifetime.
            # No retry or reallocation based on the later observed price.
            if route!='aggressive' or kind!='immediate': available=r['observed']+60
            continue
        pnl=hypothetical; balance+=pnl; peak=max(peak,balance); dd=max(dd,1-balance/peak)
        available=r['settled']
        daily[day]+=pnl
        entries.append(dict(t,observed=r['observed'],won=won,pnl=pnl))
    cost=sum(t['cost'] for t in entries); profit=sum(t['pnl'] for t in entries)
    ci=paired_ci([dict(observed=d*86400) for d in daily],list(daily.values())) if daily else dict(low=0.,high=0.)
    def describe(rs):
        if not rs: return dict(markets=0)
        return dict(markets=len(rs),win_rate=mean(v['won'] for v in rs),
            mean_probability=mean(v['probability'] for v in rs),
            mean_net=mean(v['pnl_per_contract'] for v in rs),
            mean_discount=mean(v['discount'] for v in rs),
            mean_limit=mean(v['limit'] for v in rs))
    support_stats={k:describe(v) for k,v in (
        ('all',proposals),('supported',[x for x in proposals if x['support'] is True]),
        ('rejected',[x for x in proposals if x['support'] is False]),
        ('missing',[x for x in proposals if x['support'] is None]))}
    a,b=support_stats['supported'],support_stats['rejected']
    return dict(trades=len(entries),proposed=proposed,missing=missing,rejected=rejected,
        pnl=profit,cost=cost,roi=profit/cost if cost else 0.,wins=sum(t['won'] for t in entries),
        contracts=sum(t['quantity'] for t in entries),fees=sum(t['fee'] for t in entries),
        expected=sum(t['quantity']*t['probability']-t['cost'] for t in entries),
        drawdown=dd,days=len(daily),traded_days=len({t['observed']//86400 for t in entries}),
        ci_low=ci['low'],ci_high=ci['high'],support_fraction=len(entries)/proposed if proposed else None,
        adverse_selection_gap=a['win_rate']-b['win_rate'] if a['markets'] and b['markets'] else None,
        support_stats=support_stats)

def evaluate(rows,quotes,spot,usd,m38,m41,archive_end,cutoff):
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    if boundary!=m41['fit_cutoff']: raise ValueError('M41 fit cutoff mismatch')
    parts={'fit':[r for r in train if r['settled']<boundary and r['observed']-240<boundary],
        'calibration':[r for r in train if r['observed']-240>=boundary],
        'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    expanded,coverage,_=expand(parts,quotes,spot)
    data=composite(usd['coinbase'],usd['bitstamp'])
    days={k:{r['observed']//86400 for r in rs} for k,rs in parts.items()}
    matched={}; seen=set(); matched_coverage={}
    # Index exact candle timestamps once; do not search the entire archive repeatedly.
    indexed={}
    for ticker,cs in quotes.items():
        d={}
        for c in cs:
            t=c['end_period_ts']
            if t in d: raise ValueError('Duplicate archived candle')
            d[t]=c
        indexed[ticker]=d
    for part,rs in expanded.items():
        vals=[]
        for r in rs:
            t=r['observed']; opened=t+r['horizon']*60-900
            a=aligned(data,t,opened,r['strike'])
            if a is None: continue
            c=indexed.get(r['ticker'],{}).get(t+60)
            vals.append(dict(r,usd_reference=a,passive_next=quote_support([c] if c else [],t)))
        ids={r['ticker'] for r in vals}
        if seen&ids: raise ValueError('Overlapping markets')
        seen.update(ids)
        expected=m41['matched_coverage'][part]
        if len(vals)!=expected['checkpoints'] or len(ids)!=expected['markets']: raise ValueError('M41 cohort mismatch '+part)
        matched[part]=vals
        n=sum(r['passive_next'] is not None for r in vals)
        matched_coverage[part]=dict(checkpoints=len(vals),markets=len(ids),
            next_quote_support=n,fraction=n/len(vals) if vals else 0.)
        print(part,matched_coverage[part],flush=True)
    # Reuse the frozen fit-only tables, NOT validation outcomes.
    tables=m41['audit']['fit']['favorite']
    for part in ('calibration','validation','test','extension'):
        # Existing exact controls must reproduce before evaluating new routes.
        specs=SCENARIOS if part in ('calibration','validation') else tuple((s,l) for s in (.01,.03,.05) for l in (False,True))
        for mode in ('gaussian','horizon_lower','price_lower'):
            ps=forecasts(matched[part],mode,{},tables)
            base=[aggressive_replay(matched[part],ps,days[part],.01,s,l) for s,l in specs]
            if part in ('calibration','validation'):
                old=m41['validation'][mode+':0.01']['calibration' if part=='calibration' else 'scenarios']
            else: old=m41['results'][part][{'gaussian':'m38_gaussian','horizon_lower':'fixed_primary','price_lower':'price_only'}[mode]]
            match_baseline(base,old)
    cache={}
    def predictions(part,mode):
        key=(part,mode)
        if key not in cache:
            if mode=='fav60':
                vals=[focused_probability(r,tables) for r in matched[part]]
                cache[key]=([p for p,s in vals],[s if s else 'skip' for p,s in vals])
            else: cache[key]=(forecasts(matched[part],mode,{},tables),None)
        return cache[key]
    def scenarios(part,mode,route,margin,specs=SCENARIOS):
        ps,sides=predictions(part,mode)
        out=[]
        for s,strong in specs:
            kind=('worst' if strong else 'immediate') if route=='aggressive' else ('worst' if strong else 'through')
            result=replay(matched[part],ps,days[part],route,s,margin,kind,sides)
            out.append(dict(slip=s,screen=kind,**result))
        return out
    # Availability gate is development-only, independently checked on test.
    covered=all(matched_coverage[p]['fraction']>=.95 for p in ('fit','calibration','validation'))
    validation={}; eligible={}; index={}
    for mode in MODES:
        for route in ROUTES:
            for margin in MARGINS:
                key=f'{mode}:{route}:{margin}'; index[key]=(mode,route,margin)
                c=scenarios('calibration',*index[key]); v=scenarios('validation',*index[key])
                support=covered and qualifies(c)
                validation[key]=dict(calibration=c,scenarios=v,calibration_supported=support)
                if support: eligible[key]=dict(scenarios=v)
    selected=select({k:v for k,v in eligible.items() if index[k][1]!='aggressive'})
    aggressive_selected=select({k:v for k,v in eligible.items() if index[k][1]=='aggressive'})
    results={}
    for part in ('test','extension'):
        usable=matched_coverage[part]['fraction']>=.95
        results[part]=dict(fixed_primary=scenarios(part,*index[PRIMARY],STRESS) if usable else None,
            favorite_aggressive=scenarios(part,'fav60','aggressive',.01,STRESS),
            favorite_improve=scenarios(part,'fav60','improve',.01,STRESS) if usable else None,
            market_passive=scenarios(part,'market','bid',.01,STRESS) if usable else None,
            selected=scenarios(part,*index[selected],STRESS) if selected and usable else dict(trades=0,pnl=0.,reason='No qualifying passive policy or insufficient coverage'),
            aggressive_selected=scenarios(part,*index[aggressive_selected],STRESS) if aggressive_selected and usable else None,
            no_trade=dict(trades=0,pnl=0.))
    return dict(scope='Historical price-capped passive quote-traversal proxies; not actual maker orders or fills',
        coverage=coverage,matched_coverage=matched_coverage,coverage_gate=covered,
        test_coverage_gate=matched_coverage['test']['fraction']>=.95,
        policies=len(index),calibration_supported=len(eligible),selected_policy=selected,
        aggressive_selected=aggressive_selected,fixed_primary=PRIMARY,validation=validation,results=results)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    quotes=json.load(open('horizon_quotes.json'))
    m38=json.load(open('m38-input/king_index_report.json'))
    m41=json.load(open('m41-input/king_efficiency_report.json'))
    usd={}
    for source in ('coinbase','bitstamp'):
        raw=json.load(open('m38-input/'+source+'_usd_minutes.json'))
        if raw['source']!=source: raise ValueError('Wrong independent source archive')
        usd[source]={int(k):v for k,v in raw['data'].items()}
    spot=collect_spot(int(rows[0]['observed'])-3600,int(rows[-1]['observed'])+360)
    report=evaluate(rows,quotes,spot,usd,m38,m41,archive_end,cutoff)
    Path('king_passive_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    fields=('slip','screen','trades','proposed','pnl','roi','ci_low','missing','rejected','support_fraction','adverse_selection_gap','traded_days')
    def short(s): return {k:s[k] for k in fields if k in s}
    summary={k:v for k,v in report.items() if k not in ('validation','results')}
    summary['validation']={k:dict(calibration_supported=v['calibration_supported'],
        calibration=[short(s) for s in v['calibration']],scenarios=[short(s) for s in v['scenarios']]) for k,v in report['validation'].items()}
    summary['results']=report['results']
    print(json.dumps(summary,allow_nan=False))

if __name__=='__main__': main()
