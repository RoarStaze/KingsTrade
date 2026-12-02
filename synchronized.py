"""Milestone 24: synchronized candle-relative research, no live orders."""
import math,json,time,hashlib,os
from pathlib import Path
from sync_collection import batches,retrieve
from collections import Counter
from urllib.parse import urlencode
from integrity import window,aligned_prices,probabilities,execution
from residual import EXPECTED_MODEL,score
from prices import timestamp
from quotes import fetch_json
from ml import vector
from paper import candidate,settle

SLIPS=(.01,.03)
def midpoint(q): return (q['yes']+1-q['no'])/2

def features(r):
    t=r['observed']; a=r['early']; b=r['target']
    if a['ts']!=t-60 or b['ts']!=t: raise ValueError('Misaligned quote')
    m=midpoint(b); x=r['x']
    if len(x)!=8 or not all(math.isfinite(v) for v in x): raise ValueError('Bad BTC features')
    if not 0<m<1: raise ValueError('Bad midpoint')
    logit=math.log(m/(1-m))
    return list(x)+[m,logit,b['yes']+b['no']-1,x[0]-m,x[7]/max(x[2],1e-9),midpoint(b)-midpoint(a)]

def split(rows):
    r=sorted(rows,key=lambda x:x['observed']); n=len(r)
    if n<500: raise ValueError('Insufficient synchronized rows')
    a,b=r[int(n*.6)]['observed'],r[int(n*.8)]['observed']
    return ([x for x in r if x['observed']<a and x['settled']<a],[x for x in r if a<=x['observed']<b and x['settled']<b],[x for x in r if x['observed']>=b])

def replay(rows,ps,slip,limit):
    balance=peak=2000.; fees=dd=0.; proposed=trades=wins=0; available=-math.inf
    for r,p in zip(rows,ps):
        if p is None or r['observed']<=available: continue
        q=r['target']
        t=candidate(p,{s:(q[s]+slip-.01,10) for s in ('yes','no')},balance)
        if t is None: continue
        proposed+=1
        if limit:
            t=execution(t,r['next'],p,balance)
            if t is None: continue
        result='yes' if r['outcome'] else 'no'
        balance+=settle(t,result); fees+=t['fee']; trades+=1; wins+=int(t['side']==result); available=r['settled']
        peak=max(peak,balance); dd=max(dd,1-balance/peak)
    return dict(pnl=balance-2000,trades=trades,wins=wins,proposed=proposed,fees=fees,drawdown=dd)

def choose_policy(results,market_brier):
    eligible=[]
    for name,r in results.items():
        if r['brier']>=market_brier or len(r['scenarios'])!=4: continue
        if any(s['pnl']<=0 or s['trades']<20 for s in r['scenarios']): continue
        eligible.append((min(s['pnl'] for s in r['scenarios']),-r['brier'],name))
    return max(eligible)[2] if eligible else None

def fit(train):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression,Ridge
    from sklearn.ensemble import HistGradientBoostingClassifier,HistGradientBoostingRegressor
    x=[features(r) for r in train]; y=[r['outcome'] for r in train]
    residual=[z-midpoint(r['target']) for r,z in zip(train,y)]
    models={
        'market_calibrated':('cal',LogisticRegression(C=.1,max_iter=1000)),
        'joint_logistic':('class',make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=1000))),
        'joint_boosted':('class',HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=8,min_samples_leaf=50,l2_regularization=10,random_state=42)),
        'ridge_residual':('res',make_pipeline(StandardScaler(),Ridge(alpha=50))),
        'boosted_residual':('res',HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=8,min_samples_leaf=50,l2_regularization=10,random_state=42))}
    for kind,m in models.values():
        m.fit([[v[9]] for v in x] if kind=='cal' else x,residual if kind=='res' else y)
    return models

def predict(models,rows):
    import numpy as np
    x=[features(r) for r in rows]; mids=np.array([midpoint(r['target']) for r in rows])
    out={'market':mids.tolist()}
    for name,(kind,m) in models.items():
        if kind=='res':
            delta=np.clip(m.predict(x),-.2,.2)
            for strength in (.25,.5,1.):
                out[name+'_'+str(strength)]=np.clip(mids+strength*delta,.001,.999).tolist()
        else:
            p=m.predict_proba([[v[9]] for v in x] if kind=='cal' else x)[:,1]
            out[name]=p.tolist()
            if kind!='cal': out[name+'_blend']=(.5*p+.5*mids).tolist()
    return out

def evaluate(rows,frozen,archive_end):
    archive=[r for r in rows if r['observed']<=archive_end]
    train,val,test=split(archive)
    test=[r for r in test if r['observed']>frozen['training_cutoff']]
    ext=[r for r in rows if r['observed']>archive_end]
    if min(len(train),len(val),len(test))<100: raise ValueError('Insufficient chronological comparison')
    models=fit(train); vp=predict(models,val)
    def scenarios(rs,ps): return [replay(rs,ps,s,limit) for s in SLIPS for limit in (False,True)]
    validation={k:dict(brier=score(val,p)['brier'],scenarios=scenarios(val,p)) for k,p in vp.items()}
    selected=choose_policy(validation,validation['market']['brier'])
    forecast_best=min(validation,key=lambda k:validation[k]['brier'])
    def comparison(rs):
        if not rs: return None
        ps=predict(models,rs)
        ps['frozen']=probabilities(frozen['models'],[r['x'] for r in rs])
        ps['equal_blend']=[(a+b)/2 for a,b in zip(ps['market'],ps['frozen'])]
        ps['selected_policy']=ps[selected] if selected else [None]*len(rs)
        return dict(markets=len(rs),metrics={k:score(rs,p) for k,p in ps.items() if p[0] is not None},replays={k:{str(s):dict(immediate=replay(rs,p,s,False),limit=replay(rs,p,s,True)) for s in (.01,.03,.05,.10)} for k,p in ps.items() if k in ('market','frozen','equal_blend','selected_policy',forecast_best)})
    # Re-run historical V19–22 selection algorithms with contemporaneous asks.
    # These old research modules model immediate fills only. No stale quotes used.
    from residual import evaluate as residual_evaluate
    from meta import evaluate as meta_evaluate
    from adaptive import evaluate as adaptive_evaluate
    from sizing import evaluate as sizing_evaluate
    aligned=[dict(r,up_ask=r['target']['yes'],down_ask=r['target']['no'],quote_ts=r['observed']) for r in archive]
    old={}
    for name,fn in [('v19',residual_evaluate),('v20',meta_evaluate),('v21',adaptive_evaluate),('v22',sizing_evaluate)]:
        try:
            result=fn(aligned,frozen)
            result['scope']='Synchronized candle proxies; assumed immediate fills and depth; exploratory'
            old[name]=result
        except ValueError as exc:
            old[name]=dict(status='INSUFFICIENT_OR_INVALID_DATA',reason=str(exc))
    return dict(scope='Synchronized interval-end candle proxies; no verified fills; reused archive, extension separately reported; no promotion',train=len(train),validation_markets=len(val),test_markets=len(test),extension_markets=len(ext),forecast_best=forecast_best,selected_policy=selected,validation=validation,test=comparison(test),extension=comparison(ext),corrected_previous=old)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen model digest mismatch')
    frozen=joblib.load('frozen_model.joblib')
    old=json.load(open('quotes.json')); keys={(q['ticker'],q['observed']) for q in old}; archive_end=max(t for _,t in keys)
    audited=json.load(open('integrity_rows.json')); cached={(r['ticker'],r['observed']):{k:r[k] for k in ('early','target','next')} for r in audited}
    markets=[]; seen=set()
    for m in json.load(open('settlements.json')):
        if m.get('strike_type') not in ('greater','greater_or_equal') or not m.get('floor_strike') or not m.get('settlement_ts') or m['result'] not in ('yes','no'): continue
        t=timestamp(m['close_time'])-480; settled=timestamp(m['settlement_ts'])
        if t-60<timestamp(m['open_time']) or settled<t+480: continue
        key=(m['ticker'],t)
        if t<=archive_end and key not in keys: continue
        if key in seen: raise ValueError('Duplicate market')
        seen.add(key); markets.append(dict(ticker=m['ticker'],observed=t,settled=settled,strike=float(m['floor_strike']),outcome=int(m['result']=='yes')))
    markets.sort(key=lambda r:r['observed'])
    if len(markets)<500: raise ValueError('Insufficient markets')
    windows={k:v for k,v in cached.items() if k in seen}
    checkpoint=Path('sync_quote_checkpoint.json')
    if checkpoint.exists():
        for r in json.loads(checkpoint.read_text()):
            k=(r['ticker'],r['observed'])
            w={name:r[name] for name in ('early','target','next')}
            t=k[1]
            if k in seen and all(w[name]['ts']==t+offset for name,offset in [('early',-60),('target',0),('next',60)]):
                windows[k]=w
    rejected={}
    todo=[r for r in markets if (r['ticker'],r['observed']) not in windows]
    for i,batch in enumerate(batches(todo)):
        good,bad=retrieve(batch,fetch_json,window)
        windows.update(good); rejected.update(bad)
        tmp=checkpoint.with_suffix('.tmp')
        tmp.write_text(json.dumps([dict(ticker=k[0],observed=k[1],**v) for k,v in windows.items()],allow_nan=False))
        os.replace(tmp,checkpoint)
        if i%10==0: print('Synchronized quote progress',i,len(todo),len(windows),'rejected',len(rejected),flush=True)
    with open('sync_quote_rejections.json','w') as f:
        json.dump([dict(ticker=k[0],observed=k[1],reason=v) for k,v in rejected.items()],f,indent=2)
    if len(windows)<.98*len(markets): raise ValueError('Quote coverage below 98%; refusing comparison')
    start=int(markets[0]['observed']//60)*60-3600; stop=int(markets[-1]['observed']); data={}
    for t in range(start,stop,60000):
        q=urlencode(dict(symbol='BTCUSDT',interval='1m',startTime=t*1000,endTime=min(t+60000,stop)*1000-1,limit=1000))
        for k in fetch_json('https://data-api.binance.vision/api/v3/klines?'+q):
            if int(k[0])%60000==0 and int(k[6])==int(k[0])+59999: data[int(k[0])//1000]=(float(k[4]),int(k[6]))
        time.sleep(.2)
    rows=[]; missing=Counter()
    for r in markets:
        w=windows.get((r['ticker'],r['observed']))
        if w is None: missing['quote_window']+=1; continue
        t=r['observed']
        closed=aligned_prices({i:data[i] for i in range(int(t)-1800,int(t),60) if i in data},t)
        x=vector(closed,t,r['strike'])
        if x is None: missing['btc_features']+=1; continue
        rows.append(dict(r,**w,x=x))
    with open('synchronized_rows.json','w') as f: json.dump(rows,f,allow_nan=False)
    if len(rows)<.98*len(markets): raise ValueError('Complete feature coverage below 98%; refusing comparison')
    report=evaluate(rows,frozen,archive_end)
    report.update(eligible=len(markets),complete=len(rows),cached_windows=len(cached),excluded=dict(missing),archive_end=archive_end,rejected_quote_requests=len(rejected))
    with open('synchronized_report.json','w') as f: json.dump(report,f,indent=2,allow_nan=False)
    with open('synchronized_rows.json','w') as f: json.dump(rows,f,allow_nan=False)
    print(json.dumps({k:v for k,v in report.items() if k!='corrected_previous'},allow_nan=False))
    for name,r in report['corrected_previous'].items():
        print('Corrected',name,json.dumps({k:v for k,v in r.items() if k in ('status','reason','selected','selected_threshold','metrics','replay','incumbent','filtered','selected_test','test','test_markets')},allow_nan=False))

if __name__=='__main__': main()
