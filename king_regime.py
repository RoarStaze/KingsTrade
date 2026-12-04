"""M37: daily frozen, opportunity-specific regime calibration. Historical research only."""
import json,math,hashlib
from collections import defaultdict
from statistics import median
from pathlib import Path
from king_execution import ResumeWindows,reconstruct
from king_dynamic import delayed_event,delayed_row,execution_screen,simulate
from king_reference import aligned,probability
from information import collect_spot,bars
from horizons import grouped_splits
from integrity import window
from king_value import scan,select
from king_late import qualifies
from structural import paired_ci
from paper import fee
from residual import EXPECTED_MODEL

DELAY=15
GROUPS=('global','volatility','activity','flow')
LOOKBACKS=(14,28,'static')
MODES=('mean','lower')
MARGINS=(.01,.03,.05)
SCENARIOS=((.01,False),(.01,True),(.03,False),(.03,True))
STRESS=tuple((s,l) for s in (.01,.03,.05) for l in (False,True))
PRIMARY='28:global:mean:0.01'

def thresholds(events):
    if not events: raise ValueError('Empty fit regime population')
    return {k:median(e[k] for e in events) for k in ('sigma','activity')}

def regime(e,group,limits):
    if group=='global': return 'all'
    if group=='volatility': return 'high' if e['sigma']>=limits['sigma'] else 'low'
    if group=='activity': return 'high' if e['activity']>=limits['activity'] else 'low'
    if group=='flow': return 'aligned' if e['flow']>=0 else 'opposed'
    raise ValueError('Unknown regime')

def eligible_history(history,asof,days):
    # A frozen UTC-day update; use only previously observed AND settled events.
    return [e for e in history if asof-days*86400<=e['observed']<asof and e['settled']<asof]

def estimate(events):
    if len({e['ticker'] for e in events})!=len(events): raise ValueError('Duplicate market in history')
    if len(events)<60 or len({int(e['observed']//86400) for e in events})<7: return None
    if any(e['won'] not in (0,1) or not 0<e['ask']<1 for e in events): raise ValueError('Invalid outcome or price')
    ci=paired_ci(events,[e['won']-e['ask'] for e in events])
    return dict(n=len(events),**ci)

def fair_value(e,stats,mode):
    if mode not in MODES: raise ValueError('Unknown valuation mode')
    price=e['ask']
    if stats is None: return price
    # Shrink the historical probability-minus-buy-print residual toward zero.
    # A nonpositive residual cannot reverse the frozen candidate into a new bet.
    adjustment=max(0.,stats['mean' if mode=='mean' else 'low'])*stats['n']/(stats['n']+100)
    return max(price,min(.999,price+adjustment))

def walk_forward(history,targets,days,group,limits,mode):
    memo={}; out=[]
    for e in targets:
        day=int(e['observed']//86400)*86400
        g=regime(e,group,limits); key=(day,g)
        if key not in memo:
            memo[key]=estimate([v for v in eligible_history(history,day,days) if regime(v,group,limits)==g])
        out.append(fair_value(e,memo[key],mode))
    return out

def static_forecasts(fit,targets,group,limits,mode):
    memo={}; out=[]
    for e in targets:
        g=regime(e,group,limits)
        if g not in memo: memo[g]=estimate([v for v in fit if regime(v,group,limits)==g])
        out.append(fair_value(e,memo[g],mode))
    return out

def qualify(covered,scenarios):
    return covered and qualifies(scenarios)

def regime_diagnostics(events,limits):
    out={}
    for group in GROUPS:
        groups=defaultdict(list)
        for e in events: groups[regime(e,group,limits)].append(e)
        out[group]={}
        for name,rs in groups.items():
            residual=paired_ci(rs,[e['won']-e['ask'] for e in rs])
            priced=[]; returns=[]
            for e in rs:
                p=round(e['ask']+.03,4)
                if 0<p<1:
                    priced.append(e); returns.append(e['won']-p-fee(10,p)/10)
            out[group][name]=dict(markets=len(rs),residual=residual,
                return_at_3c=paired_ci(priced,returns) if priced else None,
                supported=estimate(rs) is not None)
    return out

def replay(events,days,ps,margin,slip,screen):
    if len(events)!=len(ps): raise ValueError('Prediction length mismatch')
    rs=[]; probs=[]
    for d in sorted(days):
        rs.append(dict(ticker='day:'+str(d),observed=d*86400,settled=d*86400,horizon=0,
                       outcome=0,target=dict(yes=.51,no=.51)))
        probs.append(.5)
    for (e,r,_,_),p in zip(events,ps):
        rs.append(r); probs.append(p if e['side']=='yes' else 1-p)
    result=scan(rs,probs,None,slip,margin,screen)
    # Retain traded-day support separately from the existing all-day bootstrap.
    result['traded_days']=len({t['observed']//86400 for t in result['entries']})
    return {k:v for k,v in result.items() if k!='entries'}

def build_cohort(prior,m36,rows,quotes,spot,archive_end,cutoff,cache_path):
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    parts={'fit':[r for r in train if r['settled']<boundary and r['observed']-240<boundary],
           'calibration':[r for r in train if r['observed']-240>=boundary],
           'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    keys=[(part,e['ticker'],e['observed']) for part in parts for e in prior['diagnostic'][part]['0.03']['records']]
    cohorts={k:[] for k in parts}; days={}; coverage={}
    with ResumeWindows(cache_path,keys) as cache:
        for part,rs in parts.items():
            lookup={r['ticker']:r for r in rs}; days[part]={r['observed']//86400 for r in rs}
            es=prior['diagnostic'][part]['0.03']['records']
            if len(es)!=m36['coverage'][part]['events']: raise ValueError('M36 event count mismatch')
            complete=0
            for e in es:
                t=int(e['observed']); r=lookup[e['ticker']]
                if t!=int(r['observed'])+480-e['horizon']*60: raise ValueError('Frozen decision mismatch')
                w=window(quotes.get(e['ticker'],[]),t)
                q=reconstruct(e,r['settled'],w['next'] if w else None)
                if q['outcome']!=r['outcome']: raise ValueError('Frozen settlement mismatch')
                old=cache.take((part,e['ticker'],e['observed']))
                if old is None: continue
                a=aligned(spot,t,int(r['observed'])-420,r['strike']); b=bars(spot,t,1)
                if a is None or b is None: raise ValueError('Missing original reference')
                a.update(spot_close=b[-1]['close'],strike=r['strike'])
                p=probability(a['additive_distance'],a['sigma'],e['horizon'])
                if abs((p if e['side']=='yes' else 1-p)-e['probability'])>1e-9: raise ValueError('M34 probability mismatch')
                complete+=1
                updated=delayed_event(e,a,old['seconds'],old['trades'],DELAY)
                if updated is None: continue
                f=updated['features']
                updated.update(settled=r['settled'],sigma=a['sigma'],
                               activity=f['prints'][5],flow=(f['spot'][4]+f['prints'][3])/2)
                if updated['observed']>=updated['settled']: raise ValueError('Decision after settlement')
                screen=execution_screen(old['trades'],e['side'],updated['observed'])
                cohorts[part].append((updated,delayed_row(updated,r['settled'],screen),e,q))
            expected=m36['coverage'][part]
            if complete!=expected['complete'] or len(cohorts[part])!=expected['eligible_by_delay'][str(DELAY)]:
                raise ValueError('M36 matched cohort mismatch in '+part)
            coverage[part]=dict(events=len(es),complete=complete,eligible=len(cohorts[part]),
                fraction=len(cohorts[part])/len(es) if es else 0.)
            print(part,coverage[part],flush=True)
        cache.finish()
        if cache.truncated: raise ValueError('Truncated completed M36 archive')
    return cohorts,days,coverage

def evaluate(prior,m36,rows,quotes,spot,archive_end,cutoff,cache_path):
    cohorts,days,coverage=build_cohort(prior,m36,rows,quotes,spot,archive_end,cutoff,cache_path)
    events={k:[e for e,_,_,_ in v] for k,v in cohorts.items()}
    limits=thresholds(events['fit'])
    fit=events['fit']; history=sorted([e for v in events.values() for e in v],key=lambda e:e['observed'])
    if len({e['ticker'] for e in history})!=len(history): raise ValueError('Overlapping chronological cohorts')
    covered=all(coverage[k]['fraction']>=.8 for k in ('fit','calibration','validation'))
    def predictions(part,lookback,group,mode):
        return static_forecasts(fit,events[part],group,limits,mode) if lookback=='static' else walk_forward(history,events[part],lookback,group,limits,mode)
    def scenarios(part,lookback,group,mode,margin,specs=SCENARIOS):
        ps=predictions(part,lookback,group,mode)
        return [dict(slip=s,screen=l,**replay(cohorts[part],days[part],ps,margin,s,l)) for s,l in specs]
    def baseline(part,mode,specs=SCENARIOS):
        return [dict(slip=s,screen=l,**simulate(cohorts[part],days[part],mode,None,.01,s,l)) for s,l in specs]
    def match_baseline(new,old):
        if len(new)!=len(old) or any(a['trades']!=b['trades'] or abs(a['pnl']-b['pnl'])>1e-7 for a,b in zip(new,old)):
            raise ValueError('M36 baseline reproduction mismatch')
    baselines={}
    for part in ('calibration','validation'):
        base=baseline(part,'raw')
        match_baseline(base,m36['validation']['15:raw:0.01']['calibration' if part=='calibration' else 'scenarios'])
        baselines[part]=base
    validation={}; eligible={}; index={}
    for lookback in LOOKBACKS:
        for group in GROUPS:
            for mode in MODES:
                for margin in MARGINS:
                    key=f'{lookback}:{group}:{mode}:{margin}'; args=(lookback,group,mode,margin); index[key]=args
                    cal=scenarios('calibration',*args); val=scenarios('validation',*args)
                    support=qualify(covered,cal)
                    validation[key]=dict(calibration=cal,scenarios=val,calibration_supported=support)
                    if support: eligible[key]=dict(scenarios=val)
    selected=select(eligible)
    # Only predeclared primary and validation-selected policies receive test reporting.
    results={}
    for part in ('test','extension'):
        base=baseline(part,'raw',STRESS)
        match_baseline(base,m36['results'][part]['primary_15s'])
        results[part]=dict(m36_raw=base,immediate=baseline(part,'immediate',STRESS),
            fixed_primary=scenarios(part,*index[PRIMARY],STRESS),
            selected=scenarios(part,*index[selected],STRESS) if selected else dict(trades=0,pnl=0.,reason='No qualifying policy'),
            no_trade=dict(trades=0,pnl=0.))
    return dict(scope='Exploratory daily causal regime calibration; historical buy-print cost proxies, not fills',
        coverage=coverage,coverage_gate=covered,test_coverage_gate=coverage['test']['fraction']>=.8,
        thresholds=limits,policies=len(index),calibration_supported=len(eligible),
        selected_policy=selected,fixed_primary=PRIMARY,
        diagnostics={k:regime_diagnostics(events[k],limits) for k in ('fit','calibration','validation')},
        baselines=baselines,validation=validation,results=results)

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
    # Rebuild existing minute reference context; no new historical trade/second downloads.
    spot=collect_spot(int(rows[0]['observed'])-3600,int(rows[-1]['observed'])+360)
    report=evaluate(prior,m36,rows,quotes,spot,archive_end,cutoff,'m36-input/king_dynamic_windows.jsonl.gz')
    Path('king_regime_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    fields=('slip','screen','trades','pnl','roi','ci_low','missing','rejected')
    def short(s): return {k:s[k] for k in fields}
    summary={k:v for k,v in report.items() if k not in ('validation','results','baselines')}
    summary['validation']={k:dict(calibration_supported=v['calibration_supported'],
        calibration=[short(s) for s in v['calibration']],scenarios=[short(s) for s in v['scenarios']]) for k,v in report['validation'].items()}
    summary['results']={part:{k:[short(s) for s in v] if isinstance(v,list) else v for k,v in data.items()} for part,data in report['results'].items()}
    print(json.dumps(summary,allow_nan=False))

if __name__=='__main__': main()
