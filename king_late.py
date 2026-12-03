"""M34: frozen late disagreement and execution-cost attribution. Research only."""
import json, math, hashlib
from collections import defaultdict
from statistics import mean
from pathlib import Path
from paper import fee
from information import collect_spot
from horizons import grouped_splits
from king_reference import expand, probability, replace_signal
from king_value import scan, select
from synchronized import midpoint
from structural import paired_ci
from residual import EXPECTED_MODEL

VARIANTS=('additive','ratio_uncertainty')
MODES=('raw','half','calibrated')
MARGINS=(.01,.03,.05)
SCENARIOS=((.01,'immediate'),(.01,'worst'),(.03,'immediate'),(.03,'worst'))

def first_events(rows):
    # This frozen hypothesis depends only on the gap and time remaining.
    # Do not require unrelated flow/volatility fields to evaluate it.
    seen=set(); events=[]
    for r in sorted(rows,key=lambda r:(r['observed'],r['ticker'])):
        if r['ticker'] in seen: continue
        gap=r['x'][0]-midpoint(r['target'])
        if r['horizon']<=3 and abs(gap)>=.15:
            events.append((r,'yes' if gap>0 else 'no')); seen.add(r['ticker'])
    return events

def oriented(r,side):
    m=midpoint(r['target']); p=r['x'][0]
    return (p,m) if side=='yes' else (1-p,1-m)

def design(r,side):
    p,m=oriented(r,side)
    def logit(v):
        v=max(.001,min(.999,v))
        return math.log(v/(1-v))
    return [logit(m),logit(p)-logit(m)]

def fit_calibrator(rows):
    from sklearn.linear_model import LogisticRegression
    es=first_events(rows)
    y=[int(bool(r['outcome'])==(s=='yes')) for r,s in es]
    if len(es)<60 or len({int(r['observed']//86400) for r,s in es})<7 or min(sum(y),len(y)-sum(y))<10:
        return None
    return LogisticRegression(C=.1,max_iter=1000).fit([design(r,s) for r,s in es],y)

def forecast(rows,mode,model=None):
    if mode not in MODES: raise ValueError('Unknown mode')
    events={(r['ticker'],r['observed']):s for r,s in first_events(rows)}
    out=[]
    for r in rows:
        s=events.get((r['ticker'],r['observed']))
        m=midpoint(r['target'])
        if s is None or (mode=='calibrated' and model is None):
            out.append(m); continue
        p,b=oriented(r,s)
        if mode=='half': p=(p+b)/2
        if mode=='calibrated': p=float(model.predict_proba([design(r,s)])[0,1])
        # Never reverse the frozen hypothesis into a different trade.
        p=max(b,p)
        out.append(p if s=='yes' else 1-p)
    return out

def delayed_rows(rows):
    # Same original decision/limit; next close is only a delayed execution screen.
    # No future price or outcome enters the forecast or entry decision.
    out=[]
    for r in rows:
        n=r.get('next')
        valid=n is not None and n.get('ts')==r['observed']+60
        if valid:
            try:
                a,b=float(n['yes']),float(n['no'])
                valid=0<a<1 and 0<b<1 and a+b>=1-1e-9
            except (KeyError,TypeError,ValueError): valid=False
        out.append(dict(r,next=dict(n,yes_worst=a,no_worst=b) if valid else None))
    return out

def diagnostic(rows,slip):
    events=first_events(rows); records=[]; missing=close_ok=worst_ok=unpriceable=0
    for r,s in events:
        p,m=oriented(r,s); ask=r['target'][s]; price=round(ask+slip,4)
        if not 0<price<1:
            unpriceable+=1; continue
        cost=price+fee(10,price)/10
        y=int(bool(r['outcome'])==(s=='yes'))
        n=r.get('next')
        if n is None or n.get('ts')!=r['observed']+60: missing+=1
        else:
            close_ok+=int(n[s]<=price+1e-9)
            worst_ok+=int(n[s+'_worst']<=price+1e-9)
        records.append(dict(ticker=r['ticker'],observed=r['observed'],horizon=r['horizon'],side=s,
            ask=ask,price=price,cost=cost,probability=p,market=m,won=y,net=y-cost,
            expected=p-cost,mid_residual=y-m,price_gap=p-m))
    def summarize(rs):
        if not rs: return dict(markets=0)
        return dict(markets=len(rs),mean_net=mean(r['net'] for r in rs),mean_expected=mean(r['expected'] for r in rs),
            mean_cost=mean(r['cost'] for r in rs),win_rate=mean(r['won'] for r in rs),
            mean_probability=mean(r['probability'] for r in rs),mean_gap=mean(r['price_gap'] for r in rs),
            mean_market_residual=mean(r['mid_residual'] for r in rs),
            interval=paired_ci(rs,[r['net'] for r in rs]))
    def group(key):
        g=defaultdict(list)
        for r in records: g[key(r)].append(r)
        return {str(k):summarize(v) for k,v in sorted(g.items())}
    return dict(markets=len(events),priced_markets=len(records),unpriceable=unpriceable,
        missing_next=missing,next_close_supported=close_ok,next_worst_supported=worst_ok,
        statistics=summarize(records),by_price=group(lambda r:min(4,int(r['ask']*5))),
        by_side=group(lambda r:r['side']),by_horizon=group(lambda r:r['horizon']),
        records=records)

def qualifies(scenarios):
    s=scenarios[2]
    return s['trades']>=20 and s['pnl']>0 and s['ci_low']>0 and s['days']>=7

def replay(rows,ps,slip,margin,kind):
    if kind not in ('immediate','worst','delayed_close'): raise ValueError('Unknown scenario')
    return scan(delayed_rows(rows) if kind=='delayed_close' else rows,ps,None,slip,margin,kind!='immediate')

def compact(r):
    return {k:v for k,v in r.items() if k!='entries'}

def evaluate(rows,quotes,spot,archive_end,cutoff,incumbent):
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    parts={'fit':[r for r in train if r['settled']<boundary and r['observed']-240<boundary],
           'calibration':[r for r in train if r['observed']-240>=boundary],
           'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    expanded,coverage,basis=expand(parts,quotes,spot)
    if coverage!=incumbent['coverage']: raise ValueError('M33 coverage mismatch')
    rms=incumbent['fit_basis_uncertainty_bps']/10000
    variants={}
    for name in VARIANTS:
        variants[name]={}
        for part,rs in expanded.items():
            variants[name][part]=[replace_signal(r,probability(
                r['reference']['additive_distance' if name=='additive' else 'ratio_distance'],
                r['reference']['sigma'],r['horizon'],rms if name=='ratio_uncertainty' else 0.)) for r in rs]
    # Reproduce the original M33 exploratory discovery before examining new policies.
    reproduction=diagnostic(variants['additive']['validation'],.03)
    prior=incumbent['hypotheses']['additive']['late_disagreement']['validation']
    if reproduction['markets']!=prior['markets'] or abs(reproduction['statistics']['mean_net']-prior['net_return_3c']['mean'])>1e-10:
        raise ValueError('M33 late-disagreement reproduction mismatch')
    # Only two structurally related reference variants; fixed trigger .15, h<=3.
    # All comparisons remain exploratory because this archive has been reused.
    models={k:fit_calibrator(v['fit']) for k,v in variants.items()}
    ps={}
    for name,parts_ in variants.items():
        for mode in MODES:
            for part,rs in parts_.items():
                ps[name,mode,part]=forecast(rs,mode,models[name])
    def scenarios(name,mode,margin,part,stress=False):
        rs=variants[name][part]; p=ps[name,mode,part]
        specs=SCENARIOS if not stress else tuple((s,k) for s in (.01,.03,.05) for k in ('immediate','worst','delayed_close'))
        return [dict(slip=s,execution=k,**compact(replay(rs,p,s,margin,k))) for s,k in specs]
    raw={}; eligible={}; index={}
    for name in VARIANTS:
        for mode in MODES:
            for margin in MARGINS:
                key=f'{name}:{mode}:{margin}'
                index[key]=(name,mode,margin)
                cal=scenarios(*index[key],'calibration'); v=scenarios(*index[key],'validation')
                support=qualifies(cal)
                raw[key]=dict(calibration=cal,scenarios=v,calibration_supported=support)
                if support: eligible[key]=dict(scenarios=v)
    selected=select(eligible)
    # Fixed primary diagnostic, declared independently of validation selection.
    # Report this even if it fails promotion gates; never use it to select on test.
    primary=('additive','raw',.01)
    diag={}
    for part,rs in variants['additive'].items():
        diag[part]={str(s):diagnostic(rs,s) for s in (.01,.03,.05)}
    results={}
    for part in ('test','extension'):
        results[part]=dict(primary_diagnostic=scenarios(*primary,part,stress=True),
            selected=scenarios(*index[selected],part,stress=True) if selected else dict(trades=0,pnl=0.,reason='No qualifying policy'),
            m33=incumbent['results'][part]['corrected'],no_trade=dict(trades=0,pnl=0.))
    return dict(scope='Frozen late-market value hypothesis; minute-candle execution proxies, not verified fills',
        coverage=coverage,reproduction=dict(markets=reproduction['markets'],mean_net=reproduction['statistics']['mean_net']),
        diagnostic=diag,policies=len(index),calibration_supported=len(eligible),selected_policy=selected,
        fixed_primary='additive:raw:0.01',calibrators_available={k:v is not None for k,v in models.items()},
        validation=raw,results=results)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    quotes=json.load(open('horizon_quotes.json'))
    incumbent=json.load(open('m33-input/king_reference_report.json'))
    spot=collect_spot(int(rows[0]['observed'])-3600,int(rows[-1]['observed'])+360)
    report=evaluate(rows,quotes,spot,archive_end,cutoff,incumbent)
    Path('king_late_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    summary={k:v for k,v in report.items() if k not in ('validation','diagnostic')}
    summary['diagnostic']={part:{s:{k:v for k,v in d.items() if k!='records'} for s,d in data.items()} for part,data in report['diagnostic'].items()}
    fields=('slip','execution','trades','pnl','roi','ci_low','missing','rejected')
    summary['validation']={k:dict(calibration_supported=v['calibration_supported'],
        calibration=[{n:r[n] for n in fields} for r in v['calibration']],
        scenarios=[{n:r[n] for n in fields} for r in v['scenarios']]) for k,v in report['validation'].items()}
    print(json.dumps(summary,allow_nan=False))

if __name__=='__main__': main()
