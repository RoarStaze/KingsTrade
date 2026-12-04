"""M43: conditional valuation of hypothetical passive quote traversal, research only."""
import json,math,hashlib
from pathlib import Path
from collections import Counter,defaultdict
from statistics import mean
import numpy as np
from paper import fee
from king_passive import quote_support,supported,focused_probability,replay as prior_replay
from king_distribution import match_baseline
from king_reference import expand,aligned,probability
from king_index import composite
from information import collect_spot
from horizons import grouped_splits
from synchronized import midpoint
from structural import paired_ci
from king_value import select
from king_late import qualifies
from residual import EXPECTED_MODEL

DISCOUNTS=(0,2,4)
MODES=('unconditional','conditional_market','conditional_full','guarded_full')
MARGINS=(.01,.03,.05)
SCENARIOS=((.01,'through'),(.01,'worst'),(.03,'through'),(.03,'worst'))
STRESS=tuple((s,k) for s in (0.,.01,.03,.05) for k in ('through','worst'))
PRIMARY='guarded_full:0.01'

def limit_at(r,side,discount):
    if side not in ('yes','no') or discount not in DISCOUNTS: raise ValueError('Invalid candidate')
    other='no' if side=='yes' else 'yes'
    ask=r['target'][side]; bid=round(1-r['target'][other],4)
    if not 0<bid<=ask<1: return None
    p=math.floor((min(bid,ask-.01)-discount/100+1e-10)*100)/100
    return p if p>0 else None

def design(r,side,limit,mode):
    if mode not in ('market','full'): raise ValueError('Invalid feature mode')
    sign=1 if side=='yes' else -1
    mid=midpoint(r['target']); p=mid if sign==1 else 1-mid
    p=min(.999,max(.001,p))
    ask=r['target'][side]; spread=r['target']['yes']+r['target']['no']-1
    change=sign*(mid-midpoint(r['early']))
    h=r['horizon']/12
    a=[math.log(p/(1-p)),sign,spread,change,h,ask-limit,p-limit,change*h]
    if mode=='full':
        u=r['usd_reference']
        q=probability(u['additive_distance'],u['sigma'],r['horizon'])
        a += [q if sign==1 else 1-q,sign*u['additive_distance']*10000,u['sigma']*10000]
        a += list(r['x'])+list(r['extra'])
    if not all(math.isfinite(x) for x in a): raise ValueError('Nonfinite causal feature')
    return a

def candidates(r):
    for side in ('yes','no'):
        for discount in DISCOUNTS:
            limit=limit_at(r,side,discount)
            if limit is not None: yield side,limit

def training_examples(rows,cutoff):
    out=[]; seen=set()
    for r in rows:
        if r['observed']+60>=cutoff or r['settled']>=cutoff:
            raise ValueError('Fit embargo violation')
        key=(r['ticker'],r['observed'])
        if key in seen: raise ValueError('Duplicate fit checkpoint')
        seen.add(key)
        for side,limit in candidates(r):
            support=supported(r.get('passive_next'),dict(side=side,limit=limit),'through')
            if support is None: continue
            out.append(dict(ticker=r['ticker'],observed=r['observed'],side=side,limit=limit,
                market=design(r,side,limit,'market'),full=design(r,side,limit,'full'),
                support=int(support),won=int(bool(r['outcome'])==(side=='yes'))))
    return out

def train_models(examples):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    models={}; report={}
    for mode in ('market','full'):
        for target in ('support','conditional_win'):
            xs=examples if target=='support' else [e for e in examples if e['support']]
            labels=[e['support'] if target=='support' else e['won'] for e in xs]
            counts=Counter(e['ticker'] for e in xs); days=len({e['observed']//86400 for e in xs})
            if len(counts)<200 or days<7 or min(sum(labels),len(labels)-sum(labels))<20:
                raise ValueError('Insufficient fit support '+mode+':'+target)
            w=[1/counts[e['ticker']] for e in xs]
            model=make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=1000))
            model.fit([e[mode] for e in xs],labels,logisticregression__sample_weight=w)
            models[mode,target]=model
            report[mode+':'+target]=dict(markets=len(counts),examples=len(xs),days=days,
                positive_rate=float(np.average(labels,weights=w)))
    return models,report

def predictions(rows,models):
    # Candidate features and probabilities are computed without reading future labels.
    flat=[]; starts=[0]
    for r in rows:
        for side,limit in candidates(r): flat.append((r,side,limit))
        starts.append(len(flat))
    output={m:[[] for _ in rows] for m in MODES}
    if not flat: return output
    probs={}
    for mode in ('market','full'):
        X=[design(r,s,l,mode) for r,s,l in flat]
        for target in ('support','conditional_win'):
            probs[mode,target]=models[mode,target].predict_proba(X)[:,1]
    for i,r in enumerate(rows):
        mid=midpoint(r['target'])
        for j in range(starts[i],starts[i+1]):
            _,side,limit=flat[j]; p=mid if side=='yes' else 1-mid
            sm=float(probs['market','support'][j]); sf=float(probs['full','support'][j])
            cm=float(probs['market','conditional_win'][j]); cf=float(probs['full','conditional_win'][j])
            output['unconditional'][i].append((side,limit,p,sf))
            output['conditional_market'][i].append((side,limit,cm,sm))
            output['conditional_full'][i].append((side,limit,cf,sf))
            # Fixed 2pp haircut and no upward correction above unconditional midpoint.
            # Not a statistical confidence interval.
            output['guarded_full'][i].append((side,limit,max(0.,min(p,cf)-.02),sf))
    return output

def proposal(r,options,balance,slip,margin):
    valid=[]
    for side,limit,p,s in options:
        if side not in ('yes','no') or not all(math.isfinite(v) for v in (limit,p,s,balance)) or not 0<=p<=1 or not 0<s<=1: continue
        if not 0<limit<r['target'][side] or balance<=0: continue
        if not any(abs(limit-(limit_at(r,side,d) or 0))<1e-9 for d in DISCOUNTS): continue
        price=round(limit+slip,4)
        if not 0<price<1: continue
        for n in range(10,0,-1):
            f=fee(n,price); cost=n*price+f; unit=cost/n; edge=p-unit
            if unit>=1 or edge<margin-1e-10: continue
            budget=balance*min(.02,.25*edge/(1-unit))
            if cost>budget or cost>balance: continue
            valid.append(dict(side=side,limit=limit,price=price,quantity=n,fee=f,cost=cost,
                probability=p,support_probability=s,edge=edge,expected_per_opportunity=s*edge,
                expected_total=s*edge*n))
            break
    return max(valid,key=lambda t:(t['expected_total'],t['edge'],t['side'],t['limit']),default=None)

def replay(rows,options,days,slip,margin,kind):
    if len(rows)!=len(options): raise ValueError('Candidate mismatch')
    if kind not in ('through','worst'): raise ValueError('Invalid screen')
    used=set(); available=-math.inf; balance=peak=2000.; dd=0.
    daily=defaultdict(float,{int(d):0. for d in days})
    entries=[]; props=[]; missing=rejected=0
    for r,opts in sorted(zip(rows,options),key=lambda v:(v[0]['observed'],v[0]['ticker'])):
        daily[r['observed']//86400]+=0.
        if r['ticker'] in used or r['observed']<=available: continue
        t=proposal(r,opts,balance,slip,margin)
        if t is None: continue
        used.add(r['ticker'])
        ok=supported(r.get('passive_next'),t,kind)
        y=int(bool(r['outcome'])==(t['side']=='yes'))
        props.append(dict(t,support=ok,won=y,observed=r['observed']))
        if ok is None: missing+=1
        elif not ok: rejected+=1
        if not ok:
            available=r['observed']+60
            continue
        pnl=t['quantity']*y-t['cost']
        entries.append(dict(t,won=y,pnl=pnl,observed=r['observed']))
        balance+=pnl; peak=max(peak,balance); dd=max(dd,1-balance/peak)
        available=r['settled']; daily[r['observed']//86400]+=pnl
    cost=sum(t['cost'] for t in entries); pnl=sum(t['pnl'] for t in entries)
    ci=paired_ci([dict(observed=d*86400) for d in daily],list(daily.values())) if daily else dict(low=0.,high=0.)
    observed=[t for t in props if t['support'] is not None]
    return dict(trades=len(entries),proposed=len(props),missing=missing,rejected=rejected,pnl=pnl,
        cost=cost,roi=pnl/cost if cost else 0.,wins=sum(t['won'] for t in entries),fees=sum(t['fee'] for t in entries),
        contracts=sum(t['quantity'] for t in entries),drawdown=dd,days=len(daily),
        traded_days=len({t['observed']//86400 for t in entries}),ci_low=ci['low'],ci_high=ci['high'],
        expected=sum(t['quantity']*t['edge'] for t in entries),
        expected_opportunity=sum(t['expected_total'] for t in props),
        mean_conditional_probability=mean(t['probability'] for t in entries) if entries else None,
        conditional_win_rate=mean(t['won'] for t in entries) if entries else None,
        mean_support_probability=mean(t['support_probability'] for t in observed) if observed and kind=='through' else None,
        actual_support_rate=mean(t['support'] for t in observed) if observed else None)

def audit(rows,options):
    # Market-weighted conditional calibration across fixed candidates, not only selected entries.
    groups=defaultdict(list); support_groups=defaultdict(list)
    for r,opts in zip(rows,options):
        for side,limit,p,s in opts:
            ok=supported(r.get('passive_next'),dict(side=side,limit=limit),'through')
            if ok is None: continue
            support_groups[r['ticker']].append(((s-int(ok))**2,s,int(ok)))
            if ok:
                y=int(bool(r['outcome'])==(side=='yes'))
                groups[r['ticker']].append(((p-y)**2,p,y))
    def summarize(g):
        if not g: return None
        return dict(markets=len(g),brier=mean(mean(v[0] for v in vs) for vs in g.values()),
            predicted=mean(mean(v[1] for v in vs) for vs in g.values()),
            actual=mean(mean(v[2] for v in vs) for vs in g.values()))
    return dict(support=summarize(support_groups),conditional=summarize(groups))

def evaluate(rows,quotes,spot,usd,m41,m42,archive_end,cutoff):
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    if boundary!=m41['fit_cutoff']: raise ValueError('Fit cutoff mismatch')
    parts={'fit':[r for r in train if r['settled']<boundary and r['observed']-240<boundary],
        'calibration':[r for r in train if r['observed']-240>=boundary],
        'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    expanded,coverage,_=expand(parts,quotes,spot)
    data=composite(usd['coinbase'],usd['bitstamp'])
    matched={}; matched_coverage={}; seen=set()
    days={k:{r['observed']//86400 for r in rs} for k,rs in parts.items()}
    for part,rs in expanded.items():
        vals=[]
        for r in rs:
            t=r['observed']; opened=t+r['horizon']*60-900
            a=aligned(data,t,opened,r['strike'])
            if a is not None: vals.append(dict(r,usd_reference=a,passive_next=quote_support(quotes.get(r['ticker'],[]),t)))
        ids={r['ticker'] for r in vals}; n=sum(r['passive_next'] is not None for r in vals)
        if seen&ids: raise ValueError('Market partition overlap')
        seen.update(ids)
        expected=m42['matched_coverage'][part]
        if (len(vals),len(ids),n)!=(expected['checkpoints'],expected['markets'],expected['next_quote_support']):
            raise ValueError('M42 cohort mismatch '+part)
        matched[part]=vals; matched_coverage[part]=dict(checkpoints=len(vals),markets=len(ids),
            next_quote_support=n,fraction=n/len(vals) if vals else 0.)
        print(part,matched_coverage[part],flush=True)
    tables=m41['audit']['fit']['favorite']; baselines={}
    for part in ('calibration','validation','test','extension'):
        vals=[focused_probability(r,tables) for r in matched[part]]
        ps=[p for p,s in vals]; sides=[s or 'skip' for p,s in vals]
        specs=SCENARIOS if part in ('calibration','validation') else STRESS
        base=[dict(slip=s,screen=k,**prior_replay(matched[part],ps,days[part],'bid',s,.01,k,sides)) for s,k in specs]
        old=m42['validation'][m42['fixed_primary']]['calibration' if part=='calibration' else 'scenarios'] if part in ('calibration','validation') else m42['results'][part]['fixed_primary']
        match_baseline(base,old); baselines[part]=base
    examples=training_examples(matched['fit'],boundary)
    models,training=train_models(examples)
    print('fit-only models',training,flush=True)
    cache={}
    def pred(part,mode):
        if part not in cache: cache[part]=predictions(matched[part],models)
        return cache[part][mode]
    def scenarios(part,mode,margin,specs=SCENARIOS):
        return [dict(slip=s,screen=k,**replay(matched[part],pred(part,mode),days[part],s,margin,k)) for s,k in specs]
    covered=all(matched_coverage[p]['fraction']>=.95 for p in ('fit','calibration','validation'))
    validation={}; eligible={}; index={}
    for mode in MODES:
        for margin in MARGINS:
            key=f'{mode}:{margin}'; index[key]=(mode,margin)
            c=scenarios('calibration',*index[key]); v=scenarios('validation',*index[key])
            support=covered and qualifies(c)
            validation[key]=dict(calibration=c,scenarios=v,calibration_supported=support)
            if support: eligible[key]=dict(scenarios=v)
    selected=select({k:v for k,v in eligible.items() if index[k][0]!='unconditional'})
    control=select({k:v for k,v in eligible.items() if index[k][0]=='unconditional'})
    results={}
    for part in ('test','extension'):
        usable=matched_coverage[part]['fraction']>=.95
        results[part]=dict(m42_focused=baselines[part],
            unconditional_grid=scenarios(part,'unconditional',.01,STRESS) if usable else None,
            fixed_primary=scenarios(part,*index[PRIMARY],STRESS) if usable else None,
            fixed_full=scenarios(part,'conditional_full',.01,STRESS) if usable else None,
            selected=scenarios(part,*index[selected],STRESS) if selected and usable else dict(trades=0,pnl=0.,reason='No qualifying conditional policy or insufficient coverage'),
            control_selected=scenarios(part,*index[control],STRESS) if control and usable else None,
            no_trade=dict(trades=0,pnl=0.))
    return dict(scope='Conditional on historical next-minute quote traversal, not real fills',
        coverage=coverage,matched_coverage=matched_coverage,fit_cutoff=boundary,training=training,
        coverage_gate=covered,test_coverage_gate=matched_coverage['test']['fraction']>=.95,
        policies=len(index),calibration_supported=len(eligible),selected_policy=selected,control_selected=control,
        fixed_primary=PRIMARY,diagnostics={p:{m:audit(matched[p],pred(p,m)) for m in MODES} for p in ('calibration','validation')},
        validation=validation,results=results)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    quotes=json.load(open('horizon_quotes.json'))
    m41=json.load(open('m41-input/king_efficiency_report.json'))
    m42=json.load(open('m42-input/king_passive_report.json'))
    usd={}
    for source in ('coinbase','bitstamp'):
        raw=json.load(open('m38-input/'+source+'_usd_minutes.json'))
        if raw['source']!=source: raise ValueError('Wrong source archive')
        usd[source]={int(k):v for k,v in raw['data'].items()}
    spot=collect_spot(int(rows[0]['observed'])-3600,int(rows[-1]['observed'])+360)
    report=evaluate(rows,quotes,spot,usd,m41,m42,archive_end,cutoff)
    Path('king_conditional_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    fields=('slip','screen','trades','proposed','pnl','roi','ci_low','missing','rejected','expected_opportunity','mean_conditional_probability','conditional_win_rate','mean_support_probability','actual_support_rate')
    def short(s): return {k:s[k] for k in fields if k in s}
    summary={k:v for k,v in report.items() if k not in ('validation','results')}
    summary['validation']={k:dict(calibration_supported=v['calibration_supported'],
        calibration=[short(s) for s in v['calibration']],scenarios=[short(s) for s in v['scenarios']]) for k,v in report['validation'].items()}
    summary['results']={part:{k:[short(s) for s in v] if isinstance(v,list) else v for k,v in data.items()} for part,data in report['results'].items()}
    print(json.dumps(summary,allow_nan=False))

if __name__=='__main__': main()
