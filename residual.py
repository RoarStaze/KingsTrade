"""Retrospective market-relative residual research. No live trading."""
import math, json, hashlib

EXPECTED_MODEL='557d741121e56525058d0b7234d9e1dfebf2f304c4da3a0faec65ab4b5285b81'

def join_quotes(markets,quotes):
    bykey={}
    for q in quotes:
        k=(q['ticker'],q['observed'])
        if k in bykey: raise ValueError('Duplicate quote key')
        bykey[k]=q
    seen=set(); out=[]
    for m in markets:
        k=(m['ticker'],m['observed'])
        if k in seen: raise ValueError('Duplicate market key')
        seen.add(k); q=bykey.get(k)
        if not q: continue
        a,b=q['up_ask'],q['down_ask']
        if not (0<q['observed']-q['quote_ts']<=60 and 0<a<1 and 0<b<1 and a+b>=1-1e-9): continue
        out.append(dict(m,quote_ts=q['quote_ts'],up_ask=a,down_ask=b))
    return out

def split_rows(rows):
    r=sorted(rows,key=lambda x:x['observed']); n=len(r)
    if n<500: raise ValueError('Insufficient matched rows')
    a,b=r[int(n*.6)]['observed'],r[int(n*.8)]['observed']
    return ([x for x in r if x['observed']<a and x['settled']<a], [x for x in r if a<=x['observed']<b and x['settled']<b], [x for x in r if x['observed']>=b])

def mid(r): return (r['up_ask']+1-r['down_ask'])/2

def probability(m,residual): return min(.999,max(.001,m+min(.2,max(-.2,residual))))

def inputs(r):
    x=r['x']; m=mid(r); spread=r['up_ask']+r['down_ask']-1
    return list(x)+[m,spread,x[0]-m,x[7]/max(x[2],1e-9),x[3]/3-(x[4]-x[3])/2]

def fit_models(rows):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import Ridge
    from sklearn.ensemble import HistGradientBoostingRegressor
    x=[inputs(r) for r in rows]; y=[r['outcome']-mid(r) for r in rows]
    models={'ridge':make_pipeline(StandardScaler(),Ridge(alpha=30)), 'boosted':HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=8,min_samples_leaf=50,l2_regularization=10,random_state=42)}
    for m in models.values(): m.fit(x,y)
    return models

def score(rows,ps):
    n=len(rows)
    return dict(brier=sum((p-r['outcome'])**2 for r,p in zip(rows,ps))/n,log_loss=sum(-math.log(max(1e-9,p if r['outcome'] else 1-p)) for r,p in zip(rows,ps))/n,accuracy=sum((p>=.5)==bool(r['outcome']) for r,p in zip(rows,ps))/n)

def evaluate(rows,frozen):
    from paper import candidate, settle
    import numpy as np
    tr,va,te=split_rows(rows); te=[r for r in te if r['observed']>frozen['training_cutoff']]
    if min(len(tr),len(va),len(te))<100: raise ValueError('Insufficient post-cutoff comparison rows')
    models=fit_models(tr)
    def pred(model,rows,strength): return [probability(mid(r),strength*float(v)) for r,v in zip(rows,model.predict([inputs(r) for r in rows]))]
    choices=[(score(va,pred(m,va,s))['brier'],k,s) for k,m in models.items() for s in (.25,.5,1.)]
    _,best,strength=min(choices)
    x=np.array([r['x'] for r in te]); ps=[]
    for model,cal in frozen['models']:
        p=np.clip(model.predict_proba(x)[:,1],1e-6,1-1e-6); ps.append(cal.predict_proba(np.log(p/(1-p)).reshape(-1,1))[:,1])
    preds={'market':[mid(r) for r in te],'frozen':np.mean(ps,axis=0).tolist()}
    preds['blend']=[(a+b)/2 for a,b in zip(preds['market'],preds['frozen'])]
    preds['selected_residual']=pred(models[best],te,strength)
    def replay(probs,slip):
        balance=peak=2000.; fees=ev=dd=0.; trades=wins=0; available=-math.inf
        for r,p in zip(te,probs):
            if r['observed']<=available: continue
            q={'yes':(r['up_ask']+slip-.01,10),'no':(r['down_ask']+slip-.01,10)}
            t=candidate(p,q,balance)
            if t is None: continue
            result='yes' if r['outcome'] else 'no'; balance+=settle(t,result); fees+=t['fee']; ev+=t['quantity']*t['edge']; trades+=1; wins+=int(t['side']==result); available=r['settled']; peak=max(peak,balance); dd=max(dd,1-balance/peak)
        return dict(pnl=balance-2000,trades=trades,wins=wins,fees=fees,expected=ev,drawdown=dd)
    return dict(scope='Retrospective only; stale quote proxies, assumed depth and fills; reused historical data',train=len(tr),validation=len(va),test=len(te),test_start=te[0]['observed'],test_end=te[-1]['observed'],selected=best,strength=strength,validation_candidates=choices,metrics={k:score(te,v) for k,v in preds.items()},replay={k:{str(s):replay(v,s) for s in (.01,.03,.05)} for k,v in preds.items()})

def main(evaluator=evaluate,output='residual_report.json'):
    import time, joblib
    from urllib.parse import urlencode
    from quotes import fetch_json
    from prices import timestamp
    from ml import vector
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen model digest mismatch')
    frozen=joblib.load('frozen_model.joblib')
    markets=[]
    for m in json.load(open('settlements.json')):
        if m.get('strike_type') not in ('greater','greater_or_equal') or not m.get('floor_strike') or not m.get('settlement_ts') or m['result'] not in ('yes','no'): continue
        close=timestamp(m['close_time']); observed=close-480; settled=timestamp(m['settlement_ts'])
        if observed<timestamp(m['open_time']) or settled<close: continue
        markets.append(dict(ticker=m['ticker'],observed=observed,settled=settled,strike=float(m['floor_strike']),outcome=int(m['result']=='yes')))
    joined=join_quotes(markets,json.load(open('quotes.json')))
    if len(joined)<500: raise ValueError('Insufficient exact ticker matches')
    start=int(min(r['observed'] for r in joined)//60)*60-3600; stop=int(max(r['observed'] for r in joined)); data={}
    for t in range(start,stop,60000):
        q=urlencode(dict(symbol='BTCUSDT',interval='1m',startTime=t*1000,endTime=min(t+60000,stop)*1000-1,limit=1000))
        for k in fetch_json('https://data-api.binance.vision/api/v3/klines?'+q): data[int(k[0])//1000]=float(k[4])
        time.sleep(.2)
    rows=[]
    for r in joined:
        f=vector(data,r['observed'],r['strike'])
        if f is not None: rows.append(dict(r,x=f))
    result=evaluator(rows,frozen); result.update(matched=len(joined),feature_rows=len(rows),quote_age_min=min(r['observed']-r['quote_ts'] for r in rows),quote_age_max=max(r['observed']-r['quote_ts'] for r in rows))
    with open(output,'w') as f: json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result,allow_nan=False))

if __name__=='__main__': main()
