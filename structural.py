"""Milestone 26: structural settlement proxy research, never submits orders."""
import math,json,hashlib
import numpy as np
from information import bars,collect_spot
from synchronized import midpoint,split,replay,choose_policy,SLIPS
from residual import score,EXPECTED_MODEL

HORIZON=8
DRAWS=4096

def state(data,asof,strike):
    b=bars(data,asof,30)
    if b is None or not math.isfinite(strike) or strike<=0: return None
    closes=np.array([x['close'] for x in b],dtype=float)
    if np.any(~np.isfinite(closes)) or np.any(closes<=0): return None
    r=np.diff(np.log(closes)); weights=.94**np.arange(len(r)-1,-1,-1)
    rms=float(np.sqrt(np.mean(r*r)))
    ewma=float(np.sqrt(np.average(r*r,weights=weights)))
    recent=float(np.sqrt(np.mean(r[-5:]**2)))
    return dict(price=float(closes[-1]),strike=float(strike),rms=max(rms,1e-7),ewma=max(ewma,1e-7),ratio=recent/max(rms,1e-7))

def realized_path(data,asof,cutoff):
    if asof+480>cutoff: return None
    b=bars(data,asof+480,9)
    if b is None: return None
    v=np.array([x['close'] for x in b])
    if np.any(v<=0) or np.any(~np.isfinite(v)): return None
    return np.diff(np.log(v))

def proxy_average(paths):
    # Last 60 seconds approximated by linear interpolation between minute endpoints.
    # This is not an observed CF Benchmarks index average.
    cumulative=np.cumsum(paths,axis=1)
    return .5*(np.exp(cumulative[:,-2])+np.exp(cumulative[:,-1]))

def probability(paths,price,strike):
    average=price*proxy_average(paths)
    return float((np.count_nonzero(average>strike)+.5)/(len(average)+1))

def library(rows,data,cutoff):
    out=[]
    for r in rows:
        if r['settled']>=cutoff or r['observed']+480>=cutoff: continue
        st=state(data,r['observed'],r['strike'])
        path=realized_path(data,r['observed'],cutoff)
        if st is not None and path is not None:
            out.append((st['ratio'],path/st['ewma']))
    return out

def path_bank(history):
    rng=np.random.default_rng(26)
    if len(history)<200: raise ValueError('Insufficient historical return paths')
    paths=np.array([p for _,p in history])
    ratios=np.array([v for v,_ in history])
    bank={'gaussian':rng.standard_normal((DRAWS,HORIZON)),
          'student_t':rng.standard_t(5,(DRAWS,HORIZON))*math.sqrt(3/5),
          'empirical':paths[rng.integers(0,len(paths),DRAWS)]}
    for name,mask in [('quiet',ratios<.8),('normal',(ratios>=.8)&(ratios<=1.2)),('volatile',ratios>1.2)]:
        cohort=paths[mask]
        if len(cohort)<100: cohort=paths
        bank[name]=cohort[rng.integers(0,len(cohort),DRAWS)]
    return bank

def raw_predictions(rows,bank):
    out={k:[] for k in ('gaussian_rms','gaussian_ewma','student_t_ewma','empirical_ewma','regime_empirical')}
    for r in rows:
        s=r['state']; regime='quiet' if s['ratio']<.8 else 'volatile' if s['ratio']>1.2 else 'normal'
        for name,b,scale in [('gaussian_rms','gaussian','rms'),('gaussian_ewma','gaussian','ewma'),('student_t_ewma','student_t','ewma'),('empirical_ewma','empirical','ewma'),('regime_empirical',regime,'ewma')]:
            out[name].append(probability(bank[b]*s[scale],s['price'],s['strike']))
    return out

def paired_ci(rows,values,seed=26):
    # Resample whole UTC days, preserving intraday dependence; weighted mean per market.
    if not rows or len(rows)!=len(values): raise ValueError('Missing paired observations')
    days={}
    for r,v in zip(rows,values):
        k=int(r['observed']//86400)
        a,n=days.get(k,(0.,0)); days[k]=(a+float(v),n+1)
    blocks=np.array(list(days.values()))
    rng=np.random.default_rng(seed)
    sampled=blocks[rng.integers(0,len(blocks),size=(2000,len(blocks)))]
    totals=sampled.sum(axis=1); means=totals[:,0]/totals[:,1]
    return dict(mean=float(np.mean(values)),low=float(np.quantile(means,.025)),high=float(np.quantile(means,.975)),days=len(blocks),method='Exploratory UTC-day block bootstrap, 2000 resamples')

def evaluate(rows,spot,archive_end,cutoff):
    from sklearn.linear_model import LogisticRegression
    archive=[r for r in rows if r['observed']<=archive_end]
    train,val,test=split(archive)
    test=[r for r in test if r['observed']>cutoff]
    extension=[r for r in rows if r['observed']>archive_end]
    splits={'train':train,'validation':val,'test':test,'extension':extension}
    counts={k:len(v) for k,v in splits.items()}
    for key,rs in splits.items():
        enriched=[]
        for r in rs:
            s=state(spot,r['observed'],r['strike'])
            if s is not None: enriched.append(dict(r,state=s))
        splits[key]=enriched
        if key!='extension' and len(enriched)<.98*len(rs): raise ValueError('Structural coverage below 98%: '+key)
    train,val,test,extension=[splits[k] for k in ('train','validation','test','extension')]
    # Fit historical paths on early training only; calibration uses a later embargoed block.
    boundary=train[int(.7*len(train))]['observed']
    hist=[r for r in train if r['observed']<boundary and r['settled']<boundary]
    cal=[r for r in train if r['observed']>=boundary]
    paths=library(hist,spot,boundary); bank=path_bank(paths)
    cp=raw_predictions(cal,bank); y=[r['outcome'] for r in cal]
    def logit(p):
        p=min(.999,max(.001,p)); return math.log(p/(1-p))
    def design(rs,ps):
        return [[logit(midpoint(r['target'])),logit(p)-logit(midpoint(r['target']))] for r,p in zip(rs,ps)]
    calibrators={k:LogisticRegression(C=.1,max_iter=1000).fit(design(cal,p),y) for k,p in cp.items()}
    market_cal=LogisticRegression(C=.1,max_iter=1000).fit([[logit(midpoint(r['target']))] for r in cal],y)
    def predictions(rs):
        mm=[midpoint(r['target']) for r in rs]
        out={'market':mm,'market_calibrated':market_cal.predict_proba([[logit(m)] for m in mm])[:,1].tolist()}
        for k,p in raw_predictions(rs,bank).items():
            out[k]=p
            for w in (.25,.5): out[k+'_blend_'+str(w)]=[(1-w)*a+w*b for a,b in zip(mm,p)]
            out[k+'_calibrated']=calibrators[k].predict_proba(design(rs,p))[:,1].tolist()
        return out
    vp=predictions(val)
    validation={k:dict(**score(val,p),scenarios=[replay(val,p,s,l) for s in SLIPS for l in (False,True)]) for k,p in vp.items()}
    selected=choose_policy(validation,validation['market']['brier'])
    best=min(validation,key=lambda k:validation[k]['brier'])
    def compare(rs):
        if not rs: return None
        ps=predictions(rs)
        ps['selected_policy']=ps[selected] if selected else [None]*len(rs)
        outcomes=[r['outcome'] for r in rs]; market=ps['market']
        chosen=set(['market','market_calibrated',best,'selected_policy'])
        metrics={k:score(rs,p) for k,p in ps.items() if p[0] is not None}
        uncertainty={k:paired_ci(rs,[(a-y)**2-(b-y)**2 for a,b,y in zip(market,ps[k],outcomes)]) for k in sorted(chosen) if k!='market' and ps[k][0] is not None}
        return dict(markets=len(rs),metrics=metrics,brier_gain_ci=uncertainty,replays={k:{str(s):dict(immediate=replay(rs,ps[k],s,False),limit=replay(rs,ps[k],s,True)) for s in (.01,.03,.05,.10)} for k in sorted(chosen)})
    return dict(scope='Settlement-aware Binance BTCUSDT proxy, not CF BRTI reconstruction; reused historical archive, hypothetical depth/fills; no promotion',original_counts=counts,matched_counts={k:len(v) for k,v in splits.items()},path_library=len(paths),path_cutoff=boundary,calibration_markets=len(cal),draws=DRAWS,candidate_count=len(vp),forecast_best=best,selected_policy=selected,validation=validation,test=compare(test),extension=compare(extension))

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen model digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    if len({(r['ticker'],r['observed']) for r in rows})!=len(rows): raise ValueError('Duplicate synchronized rows')
    start=int(rows[0]['observed']//60)*60-3600; stop=int(rows[-1]['observed'])
    spot=collect_spot(start,stop); print('Structural spot minutes',len(spot),flush=True)
    result=evaluate(rows,spot,archive_end,cutoff)
    with open('structural_report.json','w') as f: json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result,allow_nan=False))

if __name__=='__main__': main()
