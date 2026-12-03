"""M33: audit USD/index vs USDT basis; causal opening-anchored proxy research."""
import math,json,hashlib
from pathlib import Path
from collections import Counter
from statistics import mean,median
import numpy as np
from information import bars,collect_spot
from horizons import grouped_splits
from king_value import checkpoint,HORIZONS,MARGINS,SLIPS,select
from king_inefficiencies import HYPOTHESES,describe,learn,probabilities,evidence
from synchronized import midpoint
from residual import EXPECTED_MODEL

VARIANTS=('legacy','additive','ratio','ratio_uncertainty')

def anchor(data,opened):
    b=bars(data,opened,2)
    if b is None: return None
    v=[x['close'] for x in b]
    if any(not math.isfinite(x) or x<=0 for x in v): return None
    # Linear interpolation proxy for the prior minute average, not BRTI itself.
    return sum(v)/2

def aligned(data,asof,opened,strike):
    if opened>=asof or not math.isfinite(strike) or strike<=0: return None
    a=anchor(data,opened); b=bars(data,asof,30)
    if a is None or b is None: return None
    v=[x['close'] for x in b]
    if any(not math.isfinite(x) or x<=0 for x in v): return None
    changes=np.diff(np.log(v))
    sigma=float(np.std(changes,ddof=1))
    if not math.isfinite(sigma) or sigma<=0: return None
    price=v[-1]
    # Opening strike is known before this decision. Correct only with past prices.
    additive=price+strike-a
    if additive<=0: return None
    return dict(basis_bps=10000*math.log(a/strike),raw_distance=math.log(price/strike),
                additive_distance=math.log(additive/strike),ratio_distance=math.log(price/a),sigma=sigma)

def probability(distance,sigma,horizon,extra_uncertainty=0.):
    if not all(math.isfinite(v) for v in (distance,sigma,horizon,extra_uncertainty)) or sigma<=0 or horizon<1 or extra_uncertainty<0:
        raise ValueError('Invalid reference probability inputs')
    # Brownian arithmetic average of last minute: variance sigma^2*(T-2/3).
    sd=math.sqrt(sigma*sigma*(horizon-2/3)+extra_uncertainty**2)
    return max(.001,min(.999,.5*(1+math.erf(distance/(math.sqrt(2)*sd)))))

def drift_sample(a,b,data,cutoff):
    # Adjacent nominal opening strikes are observed reference anchors.
    # Never use the next opening strike as a feature for the previous market.
    oa=int(a['observed'])-420; ob=int(b['observed'])-420
    if ob-oa!=900 or ob>=cutoff or max(a['settled'],b['settled'])>=cutoff: return None
    aa=anchor(data,oa); ab=anchor(data,ob)
    if aa is None or ab is None or min(a['strike'],b['strike'])<=0: return None
    return math.log(ab/b['strike'])-math.log(aa/a['strike'])

def replace_signal(r,p):
    x=list(r['x']); x[0]=p
    return dict(r,x=x)

def audit(rows,ps):
    if len(rows)!=len(ps): raise ValueError('Prediction mismatch')
    if not rows: return None
    y=[r['outcome'] for r in rows]
    gaps=[p-midpoint(r['target']) for r,p in zip(rows,ps)]
    return dict(checkpoints=len(rows),markets=len({r['ticker'] for r in rows}),
                predicted_yes=sum(p>=.5 for p in ps),observed_yes=sum(y),
                mean_probability=mean(ps),actual_yes_rate=mean(y),mean_probability_error=mean(p-z for p,z in zip(ps,y)),
                gap_mean=mean(gaps),gap_yes_10pp=sum(g>=.10 for g in gaps),gap_no_10pp=sum(g<=-.10 for g in gaps),
                brier=mean((p-z)**2 for p,z in zip(ps,y)))

def quantiles(v):
    if not v: return None
    return dict(n=len(v),mean=mean(v),median=median(v),p05=float(np.quantile(v,.05)),
                p95=float(np.quantile(v,.95)),positive=sum(x>0 for x in v),negative=sum(x<0 for x in v))

def expand(parts,quotes,spot):
    out={}; coverage={}; basis={}
    for k,rs in parts.items():
        vals=[]; bases={}
        for r in rs:
            for h in HORIZONS:
                c=checkpoint(r,quotes.get(r['ticker'],[]),spot,h)
                if c is None: continue
                a=aligned(spot,c['observed'],int(r['observed'])-420,r['strike'])
                if a is None: continue
                vals.append(dict(c,reference=a)); bases[r['ticker']]=a['basis_bps']
        out[k]=sorted(vals,key=lambda r:r['observed'])
        coverage[k]=dict(markets=len(rs),matched_markets=len(bases),checkpoints=len(vals))
        basis[k]=quantiles(list(bases.values()))
        if k!='extension' and (len(rs)<100 or len(bases)<.95*len(rs) or len(vals)<.85*len(rs)*len(HORIZONS)):
            raise ValueError('Insufficient reference coverage '+k)
    return out,coverage,basis

def evaluate(rows,quotes,spot,archive_end,cutoff,incumbent):
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    fit=[r for r in train if r['settled']<boundary and r['observed']-240<boundary]
    parts={'fit':fit,'calibration':[r for r in train if r['observed']-240>=boundary],
           'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    expanded,coverage,basis=expand(parts,quotes,spot)
    if coverage!=incumbent['coverage']: raise ValueError('M32 cohort mismatch; cannot claim matched comparison')
    fit=sorted(fit,key=lambda r:r['observed'])
    drift=[v for a,b in zip(fit,fit[1:]) if (v:=drift_sample(a,b,spot,boundary)) is not None]
    if len(drift)<100: raise ValueError('Insufficient adjacent reference pairs')
    # Full 15-minute anchor drift includes proxy averaging error. Conservative
    # uncertainty floor, not a measured future conditional variance.
    rms=math.sqrt(mean(v*v for v in drift))
    variants={}; audits={}; diagnostics={}
    for name in VARIANTS:
        variants[name]={}; audits[name]={}
        for part,rs in expanded.items():
            ps=[]
            for r in rs:
                a=r['reference']
                p=r['x'][0] if name=='legacy' else probability(a['additive_distance' if name=='additive' else 'ratio_distance'],a['sigma'],r['horizon'],rms if name=='ratio_uncertainty' else 0.)
                ps.append(p)
            variants[name][part]=[replace_signal(r,p) for r,p in zip(rs,ps)]
            audits[name][part]=audit(rs,ps)
        diagnostics[name]={h:{part:describe(variants[name][part],h) for part in ('fit','calibration','validation')} for h in HYPOTHESES}
    raw={}; eligible={}; index={}
    def scenarios(part,name,h,model,strength,margin):
        rs=variants[name][part]; ps=probabilities(rs,h,model,strength)
        return [evidence(rs,ps,s,margin,l) for s in SLIPS for l in (False,True)]
    def compact(rs): return [{k:v for k,v in r.items() if k!='entries'} for r in rs]
    for name in VARIANTS:
        for h in HYPOTHESES:
            model=learn(variants[name]['fit'],h)
            for strength in (.5,1.):
                for margin in MARGINS:
                    key=f'{name}:{h}:{strength}:{margin}'
                    index[key]=(name,h,model,strength,margin)
                    cal=scenarios('calibration',*index[key]); v=scenarios('validation',*index[key])
                    support=cal[2]['trades']>=20 and cal[2]['pnl']>0 and cal[2]['ci_low']>0 and cal[2]['days']>=7
                    raw[key]=dict(calibration=compact(cal),scenarios=compact(v),calibration_supported=support)
                    if support: eligible[key]=dict(scenarios=compact(v))
    selected={'legacy':select({k:v for k,v in eligible.items() if k.startswith('legacy:')}),
              'corrected':select({k:v for k,v in eligible.items() if not k.startswith('legacy:')})}
    # Record raw bias metrics on test for diagnosis only, never for choosing trades.
    result={}
    for part in ('test','extension'):
        if not expanded[part]: result[part]=None; continue
        result[part]={k:compact(scenarios(part,*index[v])) if v else dict(trades=0,pnl=0.,reason='No qualifying policy') for k,v in selected.items()}
        result[part]['no_trade']=dict(trades=0,pnl=0.)
        result[part]['m32']=incumbent['results'][part]['selected']
    return dict(scope='Reference proxy correction, no actual BRTI history, no live orders',coverage=coverage,
                opening_spot_vs_strike_bps=basis,fit_adjacent_basis_drift_bps=quantiles([10000*v for v in drift]),
                fit_basis_uncertainty_bps=10000*rms,audit=audits,hypotheses=diagnostics,
                policies=len(index),calibration_supported=len(eligible),selected=selected,validation=raw,results=result)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    quotes=json.load(open('horizon_quotes.json'))
    incumbent=json.load(open('m32-input/king_inefficiency_report.json'))
    spot=collect_spot(int(rows[0]['observed'])-3600,int(rows[-1]['observed'])+360)
    report=evaluate(rows,quotes,spot,archive_end,cutoff,incumbent)
    Path('king_reference_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    summary={k:v for k,v in report.items() if k not in ('validation','hypotheses')}
    summary['validation_hypotheses']={k:{h:{n:v['validation'].get(n) for n in ('markets','side_counts','net_return_3c')} for h,v in hs.items()} for k,hs in report['hypotheses'].items()}
    print(json.dumps(summary,allow_nan=False))

if __name__=='__main__': main()
