"""M49: selection-conditioned conservative calibration on frozen first-proposal tapes."""
import hashlib,json,math
from pathlib import Path
from collections import defaultdict,Counter
from statistics import mean
from king_conditional import (proposal,predictions,training_examples,train_models,replay,
    SCENARIOS,STRESS,quote_support,supported,expand,composite,aligned,grouped_splits,
    collect_spot,EXPECTED_MODEL,paired_ci)
from king_distribution import match_baseline
from king_value import select

MODES=('global_mean','global_upper','group_mean','group_upper')
MARGINS=(.01,.03,.05)
SLIPS=(0.,.01,.03,.05)
MIN_MARKETS=40
MIN_DAYS=5
SHRINK=80
PRIMARY='group_upper:0.01'

def split_calibration(rows):
    groups=defaultdict(list)
    for r in rows: groups[r['ticker']].append(r)
    keys=sorted(groups,key=lambda k:(min(r['observed'] for r in groups[k]),k))
    if len(keys)<5: raise ValueError('Insufficient calibration markets')
    cut=min(r['observed'] for r in groups[keys[int(.6*len(keys))]])
    a=[r for k in keys[:int(.6*len(keys))] if max(max(x['settled'],x['observed']+60) for x in groups[k])<cut for r in groups[k]]
    b=[r for k in keys[int(.6*len(keys)):] if min(x['observed'] for x in groups[k])>=cut for r in groups[k]]
    return a,b,cut

def tape(rows,opts,slip,kind):
    if len(rows)!=len(opts): raise ValueError('Candidate mismatch')
    used=set(); balance=2000.; available=-math.inf; out=[]
    for r,options in sorted(zip(rows,opts),key=lambda x:(x[0]['observed'],x[0]['ticker'])):
        if r['ticker'] in used or r['observed']<=available: continue
        t=proposal(r,options,balance,slip,.01)
        if t is None: continue
        used.add(r['ticker'])
        ok=supported(r.get('passive_next'),t,kind)
        y=int(bool(r['outcome'])==(t['side']=='yes'))
        out.append(dict(ticker=r['ticker'],observed=r['observed'],settled=r['settled'],
            horizon=r['horizon'],trade=t,support=ok,won=y))
        if ok:
            balance+=t['quantity']*y-t['cost']; available=r['settled']
        else: available=r['observed']+60
    return out

def keys(e):
    t=e['trade']; p=t['price']; edge=t['edge']; h=e['horizon']
    price='low' if p<.3 else 'mid' if p<.6 else 'high' if p<.8 else 'very_high'
    risk='small' if edge<.03 else 'medium' if edge<.06 else 'large'
    time='late' if h<=3 else 'middle' if h<=7 else 'early'
    return ('price:'+price,'edge:'+risk,'horizon:'+time)

def fit_penalties(events,cutoff):
    groups=defaultdict(list); seen=set()
    for e in events:
        if e['settled']>=cutoff or e['observed']+60>=cutoff: raise ValueError('Selection calibration embargo violation')
        if e['ticker'] in seen: raise ValueError('Duplicate selected market')
        seen.add(e['ticker'])
        if e['support'] is not True: continue
        for k in ('global',*keys(e)): groups[k].append(e)
    result={}
    for k,es in groups.items():
        days=len({e['observed']//86400 for e in es})
        if len(es)<MIN_MARKETS or days<MIN_DAYS: continue
        v=[e['trade']['probability']-e['won'] for e in es]
        ci=paired_ci(es,v)
        result[k]=dict(markets=len(es),days=days,mean=ci['mean'],upper=ci['high'],lower=ci['low'])
    return result

def adjusted(e,table,mode):
    p=e['trade']['probability']
    if mode=='raw': return p
    if mode not in MODES: raise ValueError('Unknown penalty mode')
    g=table.get('global')
    if g is None: return None
    field='upper' if mode.endswith('upper') else 'mean'
    penalty=max(0.,g[field])
    if mode.startswith('group'):
        for k in keys(e):
            q=table.get(k)
            if q:
                w=q['markets']/(q['markets']+SHRINK)
                penalty=max(penalty,w*q[field]+(1-w)*g[field])
    return max(0.,p-penalty)

def replay_veto(events,days,table,mode,margin):
    daily=defaultdict(float,{int(d):0. for d in days})
    balance=peak=2000.; dd=0.; entries=[]; props=[]; vetoed=missing=rejected=0
    for e in events:
        t=e['trade']; p=adjusted(e,table,mode); unit=t['cost']/t['quantity']
        if mode!='raw':
            if p is None or unit>=1 or p-unit<margin-1e-10:
                vetoed+=1; continue
            if t['cost']>balance*min(.02,.25*(p-unit)/(1-unit)) or t['cost']>balance:
                vetoed+=1; continue
        props.append(dict(e,probability=p))
        ok=e['support']
        if ok is None: missing+=1
        elif not ok: rejected+=1
        if not ok: continue
        pnl=t['quantity']*e['won']-t['cost']; balance+=pnl
        peak=max(peak,balance); dd=max(dd,1-balance/peak)
        daily[e['observed']//86400]+=pnl
        entries.append(dict(e,probability=p,pnl=pnl))
    cost=sum(e['trade']['cost'] for e in entries); pnl=sum(e['pnl'] for e in entries)
    ci=paired_ci([dict(observed=d*86400) for d in daily],list(daily.values())) if daily else dict(low=0.,high=0.)
    known=[e for e in props if e['support'] is not None]
    return dict(trades=len(entries),proposed=len(props),original_proposals=len(events),vetoed=vetoed,
        missing=missing,rejected=rejected,pnl=pnl,cost=cost,roi=pnl/cost if cost else 0.,
        wins=sum(e['won'] for e in entries),fees=sum(e['trade']['fee'] for e in entries),
        contracts=sum(e['trade']['quantity'] for e in entries),drawdown=dd,days=len(daily),
        traded_days=len({e['observed']//86400 for e in entries}),ci_low=ci['low'],ci_high=ci['high'],
        expected=sum(e['trade']['quantity']*e['probability']-e['trade']['cost'] for e in entries),
        mean_original_probability=mean(e['trade']['probability'] for e in entries) if entries else None,
        mean_conditional_probability=mean(e['probability'] for e in entries) if entries else None,
        conditional_win_rate=mean(e['won'] for e in entries) if entries else None,
        selected_brier=mean((e['probability']-e['won'])**2 for e in entries) if entries else None,
        actual_support_rate=mean(e['support'] for e in known) if known else None)

def evaluate(rows,quotes,spot,usd,m41,m42,m43,archive_end,cutoff):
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
    # Rebuild the M43 model exactly on its original fit population.
    models,training=train_models(training_examples(matched['fit'],boundary))
    print('fit-only models',training,flush=True)
    a,b,cal_cut=split_calibration(matched['calibration'])
    matched.update(adaptation=a,gate=b)
    for k in ('adaptation','gate'): days[k]={r['observed']//86400 for r in matched[k]}
    counts={k:dict(markets=len({r['ticker'] for r in v}),checkpoints=len(v)) for k,v in matched.items()}
    if {r['ticker'] for r in a}&{r['ticker'] for r in b}: raise ValueError('Calibration split overlap')
    print('selected calibration splits',counts,cal_cut,flush=True)
    covered=all(matched_coverage[k]['fraction']>=.95 for k in ('fit','calibration','validation'))
    caches={}; tapes={}
    def options(part,mode):
        if part not in caches: caches[part]=predictions(matched[part],models)
        return caches[part][mode]
    def get_tape(part,s,k):
        key=(part,s,k)
        if key not in tapes: tapes[key]=tape(matched[part],options(part,'conditional_full'),s,k)
        return tapes[key]
    def report(part,mode,margin,specs=SCENARIOS):
        return [dict(slip=s,screen=k,**replay_veto(get_tape(part,s,k),days[part],tables.get(s,{}),mode,margin)) for s,k in specs]
    # Exact baseline reproduction before new policy evaluation.
    tables={}; controls={}; guarded={}
    for part in ('calibration','validation','test','extension'):
        specs=SCENARIOS if part in ('calibration','validation') else STRESS
        prior=m43['validation']['conditional_full:0.01']['calibration' if part=='calibration' else 'scenarios'] if part in ('calibration','validation') else m43['results'][part]['fixed_full']
        raw=report(part,'raw',.01,specs)
        match_baseline(raw,prior); controls[part]=raw
        g=[dict(slip=s,screen=k,**replay(matched[part],options(part,'guarded_full'),days[part],s,.01,k)) for s,k in specs]
        old=m43['validation'][m43['fixed_primary']]['calibration' if part=='calibration' else 'scenarios'] if part in ('calibration','validation') else m43['results'][part]['fixed_primary']
        match_baseline(g,old); guarded[part]=g
    # Separate calibration cut: learn only on adaptation first proposals which
    # traversed their fixed passive limit. Gate and validation never fit penalties.
    for s in SLIPS: tables[s]=fit_penalties(get_tape('adaptation',s,'through'),cal_cut)
    print('selected penalty tables',json.dumps(tables,allow_nan=False),flush=True)
    validation={}; qualifying={}; index={}
    for mode in MODES:
        for margin in MARGINS:
            key=f'{mode}:{margin}'; index[key]=(mode,margin)
            gate=report('gate',mode,margin); val=report('validation',mode,margin)
            passed=covered and select({key:dict(scenarios=gate)})==key
            validation[key]=dict(gate=gate,scenarios=val,gate_supported=passed)
            if passed: qualifying[key]=dict(scenarios=val)
    selected=select(qualifying)
    results={}
    for part in ('test','extension'):
        usable=matched_coverage[part]['fraction']>=.95
        results[part]=dict(raw_full=controls[part],m43_guarded=guarded[part],
            fixed_primary=report(part,*index[PRIMARY],STRESS) if usable else None,
            fixed_global=report(part,'global_mean',.01,STRESS) if usable else None,
            selected=report(part,*index[selected],STRESS) if selected and usable else dict(trades=0,pnl=0.,reason='No qualifying policy or insufficient coverage'),
            no_trade=dict(trades=0,pnl=0.))
    return dict(scope='Historical selected-proposal calibration, reused archive, quote traversal not fills; veto only, no reranking',
        matched_coverage=matched_coverage,fit_cutoff=boundary,calibration_cutoff=cal_cut,counts=counts,
        training=training,baseline_reproduced=True,coverage_gate=covered,penalty_tables={str(k):v for k,v in tables.items()},
        policies=len(index),gate_supported=len(qualifying),selected_policy=selected,fixed_primary=PRIMARY,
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
    m43=json.load(open('m43-input/king_conditional_report.json'))
    usd={}
    for source in ('coinbase','bitstamp'):
        raw=json.load(open('m38-input/'+source+'_usd_minutes.json'))
        if raw['source']!=source: raise ValueError('Wrong USD archive')
        usd[source]={int(k):v for k,v in raw['data'].items()}
    spot=collect_spot(int(rows[0]['observed'])-3600,int(rows[-1]['observed'])+360)
    r=evaluate(rows,quotes,spot,usd,m41,m42,m43,archive_end,cutoff)
    Path('king_selected_report.json').write_text(json.dumps(r,indent=2,allow_nan=False))
    fields=('slip','screen','trades','proposed','original_proposals','vetoed','pnl','roi','ci_low','mean_original_probability','mean_conditional_probability','conditional_win_rate','selected_brier','expected')
    def short(s): return {k:s[k] for k in fields if k in s}
    summary={k:v for k,v in r.items() if k not in ('validation','results')}
    summary['validation']={k:dict(gate_supported=v['gate_supported'],gate=[short(s) for s in v['gate']],scenarios=[short(s) for s in v['scenarios']]) for k,v in r['validation'].items()}
    summary['results']={part:{k:[short(s) for s in v] if isinstance(v,list) else v for k,v in data.items()} for part,data in r['results'].items()}
    print('KING_SELECTED_REPORT',json.dumps(summary,allow_nan=False),flush=True)

if __name__=='__main__': main()
