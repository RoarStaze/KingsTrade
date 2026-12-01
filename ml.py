import json
from math import log, sqrt
from statistics import stdev
from prices import feature, timestamp
from training import evaluate

def vector(prices, observed, strike):
    p=feature(prices,observed,strike,480)
    if p is None: return None
    end=int(observed//60)*60
    v=[prices[end-i*60] for i in range(30,0,-1)]
    r=[log(b/a) for a,b in zip(v,v[1:])]
    return [p,log(v[-1]/strike),stdev(r),sum(r[-3:]),sum(r[-5:]),sum(r[-15:]),sum(r),stdev(r[-5:])]

def split(rows):
    rows=sorted(rows,key=lambda r:r[0])
    n=len(rows)
    if n<500: raise ValueError('Insufficient rows')
    cut=rows[int(n*.6)][0]; test=rows[int(n*.8)][0]
    return ([r for r in rows if r[1]<cut and r[0]<cut],[r for r in rows if cut<=r[0]<test and r[1]<test],[r for r in rows if r[0]>=test])

def compare(rows):
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    from sklearn.metrics import brier_score_loss, log_loss
    train,valid,test=split(rows)
    def xy(r): return np.array([x[2] for x in r]),np.array([x[3] for x in r])
    x,y=xy(train); vx,vy=xy(valid); tx,ty=xy(test)
    models={'logistic':make_pipeline(StandardScaler(),LogisticRegression(max_iter=1000)), 'boosted':HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,l2_regularization=2,random_state=42)}
    preds={'gaussian':tx[:,0],'coinflip':np.full(len(tx),.5)}
    calibration=evaluate([(a,b,f[0],z) for a,b,f,z in train+valid+test])
    bytime={r['observed']:r['p'] for r in calibration}
    preds['walk_forward']=np.array([bytime[r[0]] for r in test])
    frozen=[]
    for name,model in models.items():
        model.fit(x,y)
        vp=model.predict_proba(vx)[:,1]
        calibrator=LogisticRegression().fit(np.log(np.clip(vp,1e-6,1-1e-6)/np.clip(1-vp,1e-6,1)).reshape(-1,1),vy)
        frozen.append((model,calibrator))
        tp=model.predict_proba(tx)[:,1]
        preds[name]=calibrator.predict_proba(np.log(np.clip(tp,1e-6,1-1e-6)/np.clip(1-tp,1e-6,1)).reshape(-1,1))[:,1]
    import joblib
    joblib.dump(dict(models=frozen,training_cutoff=max(r[1] for r in train+valid)), 'frozen_model.joblib')
    preds['ensemble']=(preds['logistic']+preds['boosted'])/2
    with open('predictions.json','w') as out:
        json.dump([dict(observed=a,settled=b,p=float(p),outcome=z) for (a,b,f,z),p in zip(test,preds['ensemble'])],out)
    return dict(train=len(train),validation=len(valid),test=len(test),models={k:dict(brier=float(brier_score_loss(ty,p)),log_loss=float(log_loss(ty,p,labels=[0,1])),accuracy=float(np.mean((p>=.5)==ty))) for k,p in preds.items()},scope='Retrospective forecast comparison only; no PnL')

def main():
    import prices
    from urllib.parse import urlencode
    from urllib.request import urlopen
    import time
    markets=json.load(open('settlements.json'))
    start=int(min(timestamp(m['close_time']) for m in markets)//60)*60-3600
    stop=int(max(timestamp(m['close_time']) for m in markets))
    data={}
    for t in range(start,stop,60000):
        q=urlencode(dict(symbol='BTCUSDT',interval='1m',startTime=t*1000,endTime=min(t+60000,stop)*1000-1,limit=1000))
        with urlopen('https://data-api.binance.vision/api/v3/klines?'+q,timeout=30) as response:
            for k in json.load(response): data[int(k[0])//1000]=float(k[4])
        time.sleep(.2)
    rows=[]
    for m in markets:
        close=timestamp(m['close_time']); observed=close-480
        if not m.get('settlement_ts') or not m.get('floor_strike'): continue
        settled=timestamp(m['settlement_ts'])
        if settled<close or observed<timestamp(m['open_time']): continue
        f=vector(data,observed,float(m['floor_strike']))
        if f is not None: rows.append((observed,settled,f,int(m['result']=='yes')))
    report=compare(rows)
    with open('ml_report.json','w') as out: json.dump(report,out,indent=2)
    print(json.dumps(report,indent=2))
if __name__=='__main__': main()
