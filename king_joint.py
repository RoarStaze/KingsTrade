"""M50: coherent joint support/settlement economic value, historical research only."""
import hashlib,json,math
from pathlib import Path
from collections import Counter,defaultdict
from statistics import mean
import numpy as np
from king_conditional import (proposal,predictions,training_examples,train_models,replay,
    SCENARIOS,STRESS,quote_support,supported,expand,composite,aligned,grouped_splits,
    collect_spot,EXPECTED_MODEL,paired_ci,candidates,design)
from king_selected import split_calibration,fit_penalties,replay_veto
from king_distribution import match_baseline
from king_value import select

BASE_MODES=('joint_market','joint_full','joint_nonlinear')
MODES=BASE_MODES+('guarded_full','guarded_nonlinear')
MARGINS=(.01,.03,.05)
SLIPS=(0.,.01,.03,.05)
PRIMARY='guarded_full:0.01'

def label(support,won):
    if support is None: return None
    return 0 if not support else 2 if won else 1

def decode(v):
    if len(v)!=3 or any(not math.isfinite(x) or not 0<=x<=1 for x in v) or abs(sum(v)-1)>1e-6:
        raise ValueError('Invalid joint probability vector')
    s=v[1]+v[2]
    return (v[2]/s,min(1.,s)) if s else (0.,0.)

def joint_value(v,unit_cost):
    decode(v)
    if not math.isfinite(unit_cost) or not 0<=unit_cost<=1: raise ValueError('Invalid unit cost')
    return v[2]-unit_cost*(v[1]+v[2])

def fit_joint(examples):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier
    ys=[label(e['support'],e['won']) for e in examples]
    counts=Counter(e['ticker'] for e in examples)
    days=len({e['observed']//86400 for e in examples})
    classes=Counter(ys)
    if len(counts)<200 or days<7 or any(classes[c]<20 for c in range(3)):
        raise ValueError('Insufficient joint training support')
    w=np.array([1/counts[e['ticker']] for e in examples])
    models={}; stats={}
    for mode in BASE_MODES:
        feature='market' if mode=='joint_market' else 'full'
        X=np.asarray([e[feature] for e in examples])
        if mode=='joint_nonlinear':
            model=HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,min_samples_leaf=200,
                learning_rate=.05,l2_regularization=2.,early_stopping=False,random_state=50)
            model.fit(X,ys,sample_weight=w/w.mean())
        else:
            model=make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=1000))
            model.fit(X,ys,logisticregression__sample_weight=w)
        if list(model.classes_)!=[0,1,2]: raise ValueError('Unexpected joint class order')
        models[mode]=model
        stats[mode]=dict(markets=len(counts),days=days,examples=len(ys),
            class_counts=dict(classes),market_weighted_rates=[float(np.average(np.array(ys)==c,weights=w)) for c in range(3)])
    return models,stats

def joint_predictions(rows,models):
    flat=[]; ends=[0]
    for r in rows:
        flat.extend((r,s,l) for s,l in candidates(r)); ends.append(len(flat))
    result={m:[[] for _ in rows] for m in BASE_MODES}
    if not flat: return result
    for mode in BASE_MODES:
        X=[design(r,s,l,'market' if mode=='joint_market' else 'full') for r,s,l in flat]
        probs=models[mode].predict_proba(X)
        for i in range(len(rows)):
            for j in range(ends[i],ends[i+1]):
                _,side,limit=flat[j]; p,s=decode(probs[j])
                result[mode][i].append((side,limit,float(p),float(s)))
    return result

def fit_haircut(events,cutoff):
    known=[]; seen=set()
    for e in events:
        if e['settled']>=cutoff or e['observed']+60>=cutoff: raise ValueError('Joint calibration embargo violation')
        if e['ticker'] in seen: raise ValueError('Duplicate selected market')
        seen.add(e['ticker'])
        if e['support'] is not None: known.append(e)
    if len(known)<40 or len({e['observed']//86400 for e in known})<5: return None
    values=[]
    for e in known:
        t=e['trade']; actual=e['won']-t['cost']/t['quantity'] if e['support'] else 0.
        values.append(t['expected_total']/t['quantity']-actual)
    ci=paired_ci(known,values)
    return dict(markets=len(known),days=ci['days'],mean=ci['mean'],upper=ci['high'],lower=ci['low'])

def guarded(p,s,table):
    if table is None or s<=0: return None
    return max(0.,p-max(0.,table['upper'])/s)

def joint_audit(events):
    known=[e for e in events if e['support'] is not None]
    if not known: return dict(known=0,missing=len(events),predicted_per_contract=None,actual_per_contract=None,joint_brier=None,
        predicted_support=None,actual_support=None,predicted_supported_win=None,actual_supported_win=None)
    pred=[]; actual=[]; scores=[]; supports=[]; wins=[]
    for e in known:
        t=e['trade']; p=t['probability']; s=t['support_probability']
        v=[1-s,s*(1-p),s*p]; y=label(e['support'],e['won'])
        pred.append(t['expected_total']/t['quantity'])
        actual.append(e['won']-t['cost']/t['quantity'] if e['support'] else 0.)
        scores.append(sum((v[i]-int(y==i))**2 for i in range(3)))
        supports.append((s,int(e['support']))); wins.append((s*p,int(y==2)))
    return dict(known=len(known),missing=len(events)-len(known),predicted_per_contract=mean(pred),
        actual_per_contract=mean(actual),joint_brier=mean(scores),
        predicted_support=mean(x[0] for x in supports),actual_support=mean(x[1] for x in supports),
        predicted_supported_win=mean(x[0] for x in wins),actual_supported_win=mean(x[1] for x in wins))

def tape(rows,opts,slip,kind,margin=.01):
    if len(rows)!=len(opts): raise ValueError('Candidate mismatch')
    used=set(); balance=2000.; available=-math.inf; out=[]
    for r,options in sorted(zip(rows,opts),key=lambda x:(x[0]['observed'],x[0]['ticker'])):
        if r['ticker'] in used or r['observed']<=available: continue
        t=proposal(r,options,balance,slip,margin)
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

def evaluate(rows,quotes,spot,usd,m41,m42,m43,m49,archive_end,cutoff):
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
    examples=training_examples(matched['fit'],boundary)
    controls_models,_=train_models(examples)
    models,training=fit_joint(examples)
    print('joint fit-only models',training,flush=True)
    a,b,cal_cut=split_calibration(matched['calibration'])
    matched.update(adaptation=a,gate=b)
    for k in ('adaptation','gate'): days[k]={r['observed']//86400 for r in matched[k]}
    counts={k:dict(markets=len({r['ticker'] for r in v}),checkpoints=len(v)) for k,v in matched.items()}
    if {r['ticker'] for r in a}&{r['ticker'] for r in b}: raise ValueError('Calibration split overlap')
    print('selected calibration splits',counts,cal_cut,flush=True)
    covered=all(matched_coverage[k]['fraction']>=.95 for k in ('fit','calibration','validation'))
    controls_cache={}; joint_cache={}; tables={}; haircuts={}
    def control_options(part,mode):
        if part not in controls_cache: controls_cache[part]=predictions(matched[part],controls_models)
        return controls_cache[part][mode]
    def raw_options(part,mode):
        if part not in joint_cache: joint_cache[part]=joint_predictions(matched[part],models)
        return joint_cache[part][mode]
    for s in SLIPS:
        old=tape(matched['adaptation'],control_options('adaptation','conditional_full'),s,'through')
        tables[s]=fit_penalties(old,cal_cut)
        for mode in ('joint_full','joint_nonlinear'):
            es=tape(matched['adaptation'],raw_options('adaptation',mode),s,'through')
            haircuts[mode,s]=fit_haircut(es,cal_cut)
    print('joint selected uncertainty estimates',json.dumps({f'{m}:{s}':v for (m,s),v in haircuts.items()},allow_nan=False),flush=True)
    # Keep M49 exact veto-only controls and verify them before any selection.
    controls={}
    for part in ('test','extension'):
        c={}
        for key,mode in [('raw_full','raw'),('fixed_global','global_mean'),('fixed_primary','group_upper')]:
            res=[]
            for s,k in STRESS:
                es=tape(matched[part],control_options(part,'conditional_full'),s,k)
                res.append(dict(slip=s,screen=k,**replay_veto(es,days[part],tables[s],mode,.01)))
            match_baseline(res,m49['results'][part][key]); c[key]=res
        guarded_control=[dict(slip=s,screen=k,**replay(matched[part],control_options(part,'guarded_full'),days[part],s,.01,k)) for s,k in STRESS]
        match_baseline(guarded_control,m43['results'][part]['fixed_primary']); c['m43_guarded']=guarded_control
        controls[part]=c
    def options(part,mode,s):
        if mode in BASE_MODES: return raw_options(part,mode)
        base='joint_full' if mode=='guarded_full' else 'joint_nonlinear'
        tab=haircuts[base,s]
        out=[]
        for row in raw_options(part,base):
            vals=[]
            for side,l,p,q in row:
                v=guarded(p,q,tab)
                if v is not None: vals.append((side,l,v,q))
            out.append(vals)
        return out
    def scenario(part,mode,margin,s,k):
        es=tape(matched[part],options(part,mode,s),s,k,margin)
        # Through probabilities are not claimed calibrated for the stricter screen.
        a=joint_audit(es) if k=='through' else None
        return dict(slip=s,screen=k,**replay_veto(es,days[part],{},'raw',margin),joint=a)
    def report(part,mode,margin,specs=SCENARIOS):
        return [scenario(part,mode,margin,s,k) for s,k in specs]
    validation={}; qualified={}; index={}
    for mode in MODES:
        for margin in MARGINS:
            key=f'{mode}:{margin}'; index[key]=(mode,margin)
            gate=report('gate',mode,margin); val=report('validation',mode,margin)
            passed=covered and select({key:dict(scenarios=gate)})==key
            validation[key]=dict(gate=gate,scenarios=val,gate_supported=passed)
            if passed: qualified[key]=dict(scenarios=val)
    selected=select(qualified)
    results={}
    for part in ('test','extension'):
        usable=matched_coverage[part]['fraction']>=.95
        results[part]=dict(controls=controls[part],fixed_primary=report(part,*index[PRIMARY],STRESS) if usable else None,
            fixed_joint_full=report(part,'joint_full',.01,STRESS) if usable else None,
            fixed_joint_nonlinear=report(part,'joint_nonlinear',.01,STRESS) if usable else None,
            selected=report(part,*index[selected],STRESS) if selected and usable else dict(trades=0,pnl=0.,reason='No qualifying joint policy or insufficient coverage'),
            no_trade=dict(trades=0,pnl=0.))
    return dict(scope='Historical joint quote-traversal/settlement model, not fills; reused archive',
        matched_coverage=matched_coverage,fit_cutoff=boundary,calibration_cutoff=cal_cut,counts=counts,
        training=training,baseline_reproduced=True,coverage_gate=covered,
        uncertainty={f'{m}:{s}':v for (m,s),v in haircuts.items()},
        policies=len(index),gate_supported=len(qualified),selected_policy=selected,fixed_primary=PRIMARY,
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
    m49=json.load(open('m49-input/king_selected_report.json'))
    usd={}
    for source in ('coinbase','bitstamp'):
        raw=json.load(open('m38-input/'+source+'_usd_minutes.json'))
        if raw['source']!=source: raise ValueError('Wrong USD archive')
        usd[source]={int(k):v for k,v in raw['data'].items()}
    spot=collect_spot(int(rows[0]['observed'])-3600,int(rows[-1]['observed'])+360)
    r=evaluate(rows,quotes,spot,usd,m41,m42,m43,m49,archive_end,cutoff)
    Path('king_joint_report.json').write_text(json.dumps(r,indent=2,allow_nan=False))
    fields=('slip','screen','trades','proposed','pnl','roi','ci_low','mean_conditional_probability','conditional_win_rate','expected','joint')
    def compact(v):
        if isinstance(v,list): return [compact(x) for x in v]
        if isinstance(v,dict):
            if 'slip' in v: return {k:v[k] for k in fields if k in v}
            return {k:compact(x) for k,x in v.items()}
        return v
    print('KING_JOINT_REPORT',json.dumps(compact(r),allow_nan=False),flush=True)

if __name__=='__main__': main()
