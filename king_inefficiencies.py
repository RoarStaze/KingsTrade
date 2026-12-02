"""M32: prespecified economic hypotheses, first-event empirical fair-value corrections."""
import math,json,hashlib
from pathlib import Path
from collections import Counter
from statistics import mean
from paper import fee
from horizons import grouped_splits
from king_value import HORIZONS,MARGINS,SLIPS,checkpoint,scan,select
from information import collect_spot
from synchronized import midpoint
from residual import EXPECTED_MODEL
from structural import paired_ci

HYPOTHESES=('overreaction','underreaction','favorite_overpriced','longshot_overpriced',
            'flow_lag','volatility_extreme','spread_widening','late_disagreement')

def trigger(name,r):
    m=midpoint(r['target']); g=r['x'][0]; gap=g-m
    e=r['extra']; move=e[4]; change=e[3]; widen=e[6]; flow=e[7]
    vol=r['x'][7]/max(r['x'][2],1e-9)
    momentum=r['x'][3]/max(r['x'][2]*math.sqrt(3),1e-9)
    def side(v): return 'yes' if v>0 else 'no'
    if name=='overreaction':
        if abs(move)>=.08 and move*gap<0 and abs(gap)>=.10: return side(gap)
    elif name=='underreaction':
        if abs(move)<=.03 and abs(gap)>=.15 and abs(momentum)>=1 and gap*momentum>0: return side(gap)
    elif name=='favorite_overpriced':
        if m>=.80 or m<=.20: return 'no' if m>=.80 else 'yes'
    elif name=='longshot_overpriced':
        if m>=.80 or m<=.20: return 'yes' if m>=.80 else 'no'
    elif name=='flow_lag':
        if abs(flow)>=.40 and abs(change)<=.05 and abs(gap)>=.10 and flow*gap>0: return side(gap)
    elif name=='volatility_extreme':
        if vol>=1.50 and abs(m-.5)>=.25: return side(.5-m)
    elif name=='spread_widening':
        if widen>=.025 and r['target']['yes']+r['target']['no']>=1.04 and abs(gap)>=.15: return side(gap)
    elif name=='late_disagreement':
        if r['horizon']<=3 and abs(gap)>=.15: return side(gap)
    else: raise ValueError('Unknown hypothesis')
    return None

def first_triggers(rows,name):
    seen=set(); out=[]
    for r in sorted(rows,key=lambda r:(r['observed'],r['ticker'])):
        if r['ticker'] in seen: continue
        s=trigger(name,r)
        if s is not None:
            seen.add(r['ticker']); out.append((r,s))
    return out

def describe(rows,name):
    events=first_triggers(rows,name)
    if not events: return dict(markets=0,days=0)
    residual=[]; costs=[]; profits=[]; evaluated=[]
    for r,s in events:
        p=midpoint(r['target']); p=p if s=='yes' else 1-p
        y=r['outcome'] if s=='yes' else 1-r['outcome']
        residual.append(y-p)
        price=round(r['target'][s]+.03,4)
        if 0<price<1:
            cost=price+fee(10,price)/10
            costs.append(cost-p); profits.append(y-cost); evaluated.append(r)
    rr=[r for r,s in events]
    return dict(markets=len(rr),days=len({int(r['observed']//86400) for r in rr}),
        side_counts=dict(Counter(s for r,s in events)),
        residual=paired_ci(rr,residual),
        executable_price_proxy_count=len(costs),
        mean_cost_above_midpoint=mean(costs) if costs else None,
        net_return_3c=paired_ci(evaluated,profits) if profits else None)

def learn(rows,name):
    d=describe(rows,name)
    if d['markets']<60 or d['days']<7 or d['residual']['mean']<=0: return None
    # Shrink toward the market; never estimate more than twenty points of correction.
    correction=min(.20,d['residual']['mean']*d['markets']/(d['markets']+100))
    return dict(correction=correction,evidence=d)

def probabilities(rows,name,fit,strength):
    if fit is None: return [None]*len(rows)
    events={(r['ticker'],r['observed']):s for r,s in first_triggers(rows,name)}
    out=[]
    for r in rows:
        s=events.get((r['ticker'],r['observed']))
        m=midpoint(r['target'])
        out.append(max(.001,min(.999,m+(1 if s=='yes' else -1)*strength*fit['correction'])) if s else None)
    return out

def evidence(rows,ps,slip,margin,limit):
    if len(rows)!=len(ps): raise ValueError('Prediction mismatch')
    # Non-events are exactly market-priced; they cannot pass a positive margin.
    # Keep them in the replay so no-trade days remain in the uncertainty estimate.
    vals=[midpoint(r['target']) if p is None else p for r,p in zip(rows,ps)]
    report=scan(rows,vals,None,slip,margin,limit)
    report['trigger_markets']=len({r['ticker'] for r,p in zip(rows,ps) if p is not None})
    return report

def evaluate(rows,quotes,spot,archive_end,cutoff,incumbent):
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    parts={'fit':[r for r in train if r['settled']<boundary and r['observed']-240<boundary],
           'calibration':[r for r in train if r['observed']-240>=boundary],
           'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    expanded={}; coverage={}
    for k,rs in parts.items():
        v=[x for r in rs for h in HORIZONS if (x:=checkpoint(r,quotes.get(r['ticker'],[]),spot,h)) is not None]
        expanded[k]=sorted(v,key=lambda r:r['observed'])
        coverage[k]=dict(markets=len(rs),matched_markets=len({r['ticker'] for r in v}),checkpoints=len(v))
        if k!='extension' and (len(rs)<100 or coverage[k]['matched_markets']<.95*len(rs) or len(v)<.85*len(rs)*len(HORIZONS)): raise ValueError('Insufficient causal coverage '+k)
    if incumbent['coverage']!=coverage: raise ValueError('M31 cohort mismatch')
    hypotheses={}; validation={}; index={}; raw={}
    def scenarios(part,name,fit,strength,margin):
        rs=expanded[part]; ps=probabilities(rs,name,fit,strength)
        return [evidence(rs,ps,s,margin,l) for s in SLIPS for l in (False,True)]
    def compact(rs): return [{k:v for k,v in r.items() if k!='entries'} for r in rs]
    for name in HYPOTHESES:
        fit=learn(expanded['fit'],name)
        hypotheses[name]=dict(fit=describe(expanded['fit'],name),calibration=describe(expanded['calibration'],name),validation=describe(expanded['validation'],name),learned=fit)
        for strength in (.5,1.):
            for margin in MARGINS:
                key=f'{name}:{strength}:{margin}'
                index[key]=(name,fit,strength,margin)
                cal=scenarios('calibration',*index[key])
                v=scenarios('validation',*index[key])
                support=cal[2]['trades']>=20 and cal[2]['pnl']>0 and cal[2]['ci_low']>0 and cal[2]['days']>=7
                raw[key]=dict(calibration=compact(cal),scenarios=compact(v),calibration_supported=support)
                if support: validation[key]=dict(scenarios=compact(v))
    selected=select(validation)
    result={}
    for part in ('test','extension'):
        if not expanded[part]: result[part]=None; continue
        result[part]=dict(selected=compact(scenarios(part,*index[selected])) if selected else dict(trades=0,pnl=0.,reason='No qualifying hypothesis'),no_trade=dict(trades=0,pnl=0.),m31=incumbent['results'][part])
    return dict(scope='Prespecified economic hypotheses; exploratory historical candle proxies; no depth or actual fills',
                coverage=coverage,hypotheses=hypotheses,policies=len(index),calibration_supported=len(validation),
                selected_policy=selected,validation=raw,results=result)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    quotes=json.load(open('horizon_quotes.json'))
    incumbent=json.load(open('m31-input/king_mispricing_report.json'))
    spot=collect_spot(int(rows[0]['observed'])-3600,int(rows[-1]['observed'])+360)
    report=evaluate(rows,quotes,spot,archive_end,cutoff,incumbent)
    Path('king_inefficiency_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    rank=sorted(report['validation'],key=lambda k:min(s['pnl'] for s in report['validation'][k]['scenarios']),reverse=True)
    print(json.dumps({k:v for k,v in report.items() if k!='validation'}|dict(validation_top={k:dict(calibration_supported=report['validation'][k]['calibration_supported'],scenarios=[{n:s[n] for n in ('trades','pnl','roi','ci_low','missing','rejected','trigger_markets')} for s in report['validation'][k]['scenarios']]) for k in rank[:8]}),allow_nan=False))

if __name__=='__main__': main()
