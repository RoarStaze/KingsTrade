"""M52: acquisition-conditioned economic value on frozen M34/M36 opportunities."""
import gzip,hashlib,json,math
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean
from paper import fee
from king_execution import pre_features
from king_execution_evidence import PARTS,COUNTS,RESERVES,entry_prices,audit_event,route_report
from king_passive import quote_support
from king_value import select
from structural import paired_ci
from horizons import grouped_splits
from residual import EXPECTED_MODEL

ROUTES=('immediate','passive')
MODES=('market','full')
MARGINS=(.01,.03,.05)
SCENARIOS=((.01,'through'),(.01,'worst'),(.03,'through'),(.03,'worst'))
STRESS=tuple((s,k) for s in RESERVES for k in ('through','worst'))

def mirror(e):
    return dict(e,side='no' if e['side']=='yes' else 'yes',
        ask=round(e['ask']+1-2*e['market'],8),market=1-e['market'],
        probability=1-e['probability'],won=1-e['won'],original=False)

def joint_ev(s,w,c):
    if not all(math.isfinite(v) for v in (s,w,c)) or not 0<=w<=s<=1 or not 0<=c<=1:
        raise ValueError('Invalid joint economic probabilities or cost')
    return w-c*s

def evidence_label(s,y):
    return None if s is None else 2 if s and y else 1 if s else 0

def choose(options,balance,margin):
    if not math.isfinite(balance) or balance<=0: return None
    out=[]
    for o in options:
        price,s,w=o['price'],o['s'],o['w']
        if not 0<price<1 or not 0<s<=1 or not 0<=w<=s: continue
        p=w/s
        for n in range(10,0,-1):
            f=fee(n,price); cost=n*price+f; c=cost/n
            if c>=1: continue
            ev=joint_ev(s,w,c); edge=p-c
            if ev<margin-1e-10 or edge<=0: continue
            if cost>balance*min(.02,.25*edge/(1-c)): continue
            out.append(dict(side=o['side'],route=o['route'],quantity=n,cost=cost,fee=f,
                            price=price,expected=n*ev,s=s,w=w,p=p,edge=edge))
            break
    return max(out,key=lambda t:(t['expected'],t['edge'],t['route'],t['side']),default=None)

def replay(events,margin,screen):
    if screen not in ('through','worst'): raise ValueError('Unknown execution screen')
    balance=peak=2000.; available=-math.inf; drawdown=0.; daily=defaultdict(float)
    proposed=missing=rejected=0; entries=[]; expected=0.; predicted=[]; actual=[]
    conditional=[]; wins=[]; used=set()
    for e in sorted(events,key=lambda r:(r['observed'],r['ticker'])):
        day=e['observed']//86400; daily[day]+=0
        if e['ticker'] in used or e['observed']<=available: continue
        t=choose(e['options'],balance,margin)
        if t is None: continue
        used.add(e['ticker']); proposed+=1; expected+=t['expected']
        o=next(x for x in e['options'] if x['side']==t['side'] and x['route']==t['route'])
        support=o[screen]
        if support is None: missing+=1
        else:
            predicted.append(t['expected']/t['quantity'])
            actual.append(o['won']-t['cost']/t['quantity'] if support else 0.)
        if not support:
            rejected+=int(support is False); available=e['observed']+60; continue
        pnl=t['quantity']*o['won']-t['cost']
        entries.append(dict(t,pnl=pnl,won=o['won']))
        conditional.append(t['p']); wins.append(o['won'])
        balance+=pnl; peak=max(peak,balance); drawdown=max(drawdown,1-balance/peak)
        daily[day]+=pnl; available=e['settled']
    cost=sum(t['cost'] for t in entries); pnl=sum(t['pnl'] for t in entries)
    ci=paired_ci([dict(observed=d*86400) for d in daily],list(daily.values())) if daily else dict(low=0.,high=0.)
    return dict(trades=len(entries),proposed=proposed,missing=missing,rejected=rejected,pnl=pnl,cost=cost,
        roi=pnl/cost if cost else 0.,fees=sum(t['fee'] for t in entries),drawdown=drawdown,days=len(daily),
        ci_low=ci['low'],ci_high=ci['high'],expected=expected,expected_per_known=mean(predicted) if predicted else None,
        actual_per_known=mean(actual) if actual else None,predicted_supported_win=mean(conditional) if conditional else None,
        supported_win_rate=mean(wins) if wins else None,route_counts=dict(Counter(t['route'] for t in entries)),
        side_counts=dict(Counter(t['side'] for t in entries)))

def qualify(scenarios):
    return len(scenarios)==4 and all(not x['missing'] for x in scenarios) and select({'x':dict(scenarios=scenarios)})=='x'

def feature(e,f,route,reserve,mode):
    ask,limit=entry_prices(e)
    price=ask if route=='immediate' else limit
    if price is None or not 0<price+reserve<1: return None
    z=[e['market'],e['probability']-e['market'],e['horizon']/3,ask-e['market'],price,
       price+reserve,e['probability']-price-reserve,int(e['side']=='yes')]
    if mode=='full':
        if f is None: return None
        z+=f['spot']+f['prints']
    if not all(math.isfinite(v) for v in z): raise ValueError('Invalid causal feature')
    return z

def route_data(e,q,trade,reserve):
    a=audit_event(e,q,trade,reserve); ask,limit=entry_prices(e)
    out={}
    for route,price in [('immediate',ask),('passive',limit)]:
        if price is None or not 0<price+reserve<1: continue
        if route=='immediate':
            support=a['immediate_print_volume']
            worst=None if support is None or q is None else support and q[e['side']]['high']<=price+reserve+1e-9
        else:
            x,y=a['passive_both'],a['passive_print_volume']
            support=None if x is None or y is None else x and y
            z=a['passive_quote_worst']
            worst=None if support is None or z is None else support and z
        out[route]=dict(side=e['side'],route=route,price=round(price+reserve,4),through=support,worst=worst,won=e['won'])
    return a,out

def fit_binary(xs,ys,weights):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    if len(ys)<40: return None
    # Conservative finite estimate when minority support is too sparse for a regression.
    if min(sum(ys),len(ys)-sum(ys))<10:
        return float((sum(y*w for y,w in zip(ys,weights))+1)/(sum(weights)+2))
    m=make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=1000))
    return m.fit(xs,ys,logisticregression__sample_weight=weights)

def predict_binary(m,x):
    return m if isinstance(m,float) else float(m.predict_proba([x])[0,1])

def fit_route(rows,route,reserve,mode):
    xs=[]; ys=[]; tickers=[]
    for r in rows:
        for a in r['sides']:
            o=a['routes'][reserve].get(route)
            x=feature(a['event'],a['pre'],route,reserve,mode)
            if o is None or x is None or o['through'] is None: continue
            xs.append(x); ys.append(evidence_label(o['through'],o['won'])); tickers.append(r['ticker'])
    if len(set(tickers))<100 or len({r['observed']//86400 for r in rows})<7: return None
    cnt=Counter(tickers); weights=[1/cnt[t] for t in tickers]
    support=fit_binary(xs,[int(y>0) for y in ys],weights)
    ix=[i for i,y in enumerate(ys) if y>0]
    win=fit_binary([xs[i] for i in ix],[int(ys[i]==2) for i in ix],[weights[i] for i in ix])
    if support is None or win is None: return None
    return support,win

def options(rows,models,reserve,mode,route_mode):
    output=[]
    for r in rows:
        opts=[]
        for a in r['sides']:
            for route in ROUTES:
                if route_mode!='mixed' and route!=route_mode: continue
                o=a['routes'][reserve].get(route)
                if o is None: continue
                if mode=='raw':
                    if not a['event']['original'] or route!='immediate': continue
                    s=1.; p=a['event']['probability']
                else:
                    x=feature(a['event'],a['pre'],route,reserve,mode)
                    m=models.get((mode,route,reserve))
                    if x is None or m is None: continue
                    s=predict_binary(m[0],x); p=predict_binary(m[1],x)
                opts.append(dict(o,s=s,w=s*p))
        output.append(dict(ticker=r['ticker'],observed=r['observed'],settled=r['settled'],options=opts))
    return output

def evaluate(prior,quotes,windows,rows,archive_end,cutoff,m51,research_hook=None):
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    source={'fit':[r for r in train if r['settled']<boundary and r['observed']-240<boundary],
        'calibration':[r for r in train if r['observed']-240>=boundary],
        'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    keys={}; parts={p:[] for p in PARTS}; seen=set()
    for part,count in zip(PARTS,COUNTS):
        lookup={r['ticker']:r for r in source[part]}
        es=prior['diagnostic'][part]['0.03']['records']
        if len(es)!=count: raise ValueError('M34 cohort mismatch')
        for e in es:
            ticker=e['ticker']; r=lookup[ticker]; t=e['observed']
            if ticker in seen or t!=r['observed']+480-e['horizon']*60 or e['won']!=int(bool(r['outcome'])==(e['side']=='yes')) or r['settled']<t+60:
                raise ValueError('Frozen opportunity mismatch')
            if part=='fit' and (r['settled']>=boundary or t+60>=boundary): raise ValueError('Fit embargo violation')
            seen.add(ticker); keys[part,ticker,t]=dict(e,settled=r['settled'],original=True)
    archive=set(); original=defaultdict(list)
    def add(k,seconds,trades):
        part,ticker,t=k; e=keys[k]; q=quote_support(quotes.get(ticker,[]),t); sides=[]
        for side in (e,mirror(e)):
            f=pre_features(side,seconds,trades) if seconds is not None and trades is not None else None
            rs={}
            for reserve in RESERVES:
                audit,rs[reserve]=route_data(side,q,trades,reserve)
                if side['original']: original[part,reserve].append(audit)
            sides.append(dict(event=side,pre=f,routes=rs))
        parts[part].append(dict(ticker=ticker,observed=t,settled=e['settled'],sides=sides))
    for w in windows:
        k=(w['part'],w['ticker'],w['observed'])
        if k not in keys or k in archive: raise ValueError('Foreign or duplicate archived window')
        archive.add(k); add(k,w['seconds'],w['trades'])
    for k in keys.keys()-archive: add(k,None,None)
    for part in PARTS:
        for reserve in RESERVES:
            events=original[part,reserve]
            matched=[e for e in events if e['quote_window_known'] and e['print_window_known'] and e['immediate_cost'] is not None and e['passive_cost'] is not None]
            old=m51['results'][part]['reserves'][str(reserve)]
            if len(matched)!=old['matched_count']: raise ValueError('M51 matched count mismatch')
            for route in ('immediate_quote','passive_both','passive_quote_worst'):
                now=route_report(matched,route); before=old['matched'][route]
                if now['supported']!=before['supported'] or abs(now['pnl']-before['pnl'])>1e-8: raise ValueError('M51 baseline mismatch')
    # All comparisons are on the original market universe; full model may abstain for missing causal features.
    coverage={part:dict(markets=len(rs),archived=sum((part,r['ticker'],r['observed']) in archive for r in rs),
        causal=sum(all(a['pre'] is not None for a in r['sides']) for r in rs)) for part,rs in parts.items()}
    covered=all(coverage[p]['archived']>=.95*coverage[p]['markets'] and coverage[p]['causal']>=.8*coverage[p]['markets'] for p in ('fit','calibration','validation','test'))
    models={(m,r,s):fit_route(parts['fit'],r,s,m) for m in MODES for r in ROUTES for s in RESERVES}
    print('M52 coverage',coverage,flush=True)
    cached={}
    def report(part,mode,route,margin,specs):
        out=[]
        for s,k in specs:
            key=(part,mode,route,s)
            if key not in cached: cached[key]=options(parts[part],models,s,mode,route)
            out.append(dict(reserve=s,screen=k,**replay(cached[key],margin,k)))
        return out
    idx={}; eligible={}; validation={}
    for m in MODES:
        for r in (*ROUTES,'mixed'):
            for margin in MARGINS:
                key=f'{m}:{r}:{margin}'; idx[key]=(m,r,margin)
                cal=report('calibration',m,r,margin,SCENARIOS); v=report('validation',m,r,margin,SCENARIOS)
                passed=covered and qualify(cal) and qualify(v)
                validation[key]=dict(calibration=cal,scenarios=v,qualified=passed)
                if passed: eligible[key]=dict(scenarios=v)
    selected=select(eligible); results={}
    for part in ('test','extension'):
        results[part]=dict(raw=report(part,'raw','immediate',.01,STRESS),
            fixed_market=report(part,'market','mixed',.01,STRESS),
            fixed_full=report(part,'full','mixed',.01,STRESS),
            fixed_immediate=report(part,'full','immediate',.01,STRESS),
            fixed_passive=report(part,'full','passive',.01,STRESS),
            selected=report(part,*idx[selected],STRESS) if selected else dict(trades=0,pnl=0.),
            no_trade=dict(trades=0,pnl=0.))
    result=dict(scope='Historical acquisition evidence only; no actual fills, reused cohort',coverage=coverage,
        coverage_gate=covered,fit_cutoff=boundary,m51_baseline_reproduced=True,
        models={f'{m}:{r}:{s}':v is not None for (m,r,s),v in models.items()},
        policies=len(idx),qualified=len(eligible),selected_policy=selected,validation=validation,results=results)
    return result if research_hook is None else research_hook(parts,models,result)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    prior=json.loads(Path('m34-input/king_late_report.json').read_text())
    quotes=json.loads(Path('horizon-input/horizon_quotes.json').read_text())
    m51=json.loads(Path('m51-input/king_execution_evidence_report.json').read_text())
    rows=sorted(json.loads(Path('synchronized_rows.json').read_text()),key=lambda r:r['observed'])
    archive_end=json.loads(Path('synchronized_report.json').read_text())['archive_end']
    with gzip.open('m36-input/king_dynamic_windows.jsonl.gz','rt',encoding='utf-8') as f:
        report=evaluate(prior,quotes,(json.loads(line) for line in f),rows,archive_end,cutoff,m51)
    Path('king_adverse_value_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    print('M52_SUMMARY',json.dumps({k:v for k,v in report.items() if k!='validation'},allow_nan=False),flush=True)

if __name__=='__main__': main()
