"""Offline meta-label research; never changes live trading."""
import math,json

def partition(rows):
    rows=sorted(rows,key=lambda r:r['observed']); n=len(rows)
    if n<500: raise ValueError('Insufficient rows')
    cuts=[rows[int(n*f)]['observed'] for f in (.4,.5,.7,.8)]+[math.inf]
    return [([r for r in rows if r['observed']<a and r['settled']<a], [r for r in rows if a<=r['observed']<b and r['settled']<b]) for a,b in zip(cuts,cuts[1:])]

def feature(r,p,res,t):
    from math import log
    sign=1 if t['side']=='yes' else -1
    orient=lambda v: v if sign==1 else 1-v
    m=(r['up_ask']+1-r['down_ask'])/2; x=r['x']
    return [orient(p),orient(res),orient(m),sign*(p-m),sign*(res-p),t['cost']/t['quantity'],t['edge'],r['up_ask']+r['down_ask']-1,orient(x[0]),sign*x[1],x[2],sign*x[3],sign*x[4],sign*x[5],sign*x[6],x[7]]

def allowed(p,t,threshold):
    return threshold is None or p-t['cost']/t['quantity']>=threshold

def choose(results):
    base=results[None]
    valid=[(v['pnl'],k) for k,v in results.items() if k is not None and v['trades']>=.4*base['trades'] and v['pnl']>base['pnl']]
    return max(valid)[1] if valid else None

def refit(history):
    import numpy as np
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier
    history=sorted(history,key=lambda r:r['observed'])
    cut=history[int(.8*len(history))]['observed']
    train=[r for r in history if r['settled']<cut and r['observed']<cut]
    cal=[r for r in history if r['observed']>=cut]
    if min(len(train),len(cal))<100: raise ValueError('Insufficient surrogate history')
    models=[]
    for model in (make_pipeline(StandardScaler(),LogisticRegression(max_iter=1000)),HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,l2_regularization=2,random_state=42)):
        model.fit([r['x'] for r in train],[r['outcome'] for r in train])
        p=np.clip(model.predict_proba([r['x'] for r in cal])[:,1],1e-6,1-1e-6)
        calibrator=LogisticRegression().fit(np.log(p/(1-p)).reshape(-1,1),[r['outcome'] for r in cal])
        models.append((model,calibrator))
    return models

def forecasts(history,block,models):
    import numpy as np
    from residual import fit_models,inputs,mid,probability
    x=[r['x'] for r in block]; ps=[]
    for model,cal in models:
        p=np.clip(model.predict_proba(x)[:,1],1e-6,1-1e-6)
        ps.append(cal.predict_proba(np.log(p/(1-p)).reshape(-1,1))[:,1])
    residual=fit_models(history)['boosted']
    rs=[probability(mid(r),.5*float(v)) for r,v in zip(block,residual.predict([inputs(r) for r in block]))]
    return [(r,float(p),q) for r,p,q in zip(block,np.mean(ps,axis=0),rs)]

def propose(r,p,balance,slip):
    from paper import candidate
    return candidate(p,{'yes':(r['up_ask']+slip-.01,10),'no':(r['down_ask']+slip-.01,10)},balance)

def replay(rows,model,threshold,slip):
    from paper import settle
    balance=peak=2000.; fees=dd=0.; trades=wins=0; available=-math.inf
    for r,p,res in rows:
        if r['observed']<=available: continue
        t=propose(r,p,balance,slip)
        if t is None: continue
        if threshold is not None:
            q=float(model.predict_proba([feature(r,p,res,t)])[0,1])
            if not allowed(q,t,threshold): continue
        result='yes' if r['outcome'] else 'no'
        balance+=settle(t,result); trades+=1; wins+=int(t['side']==result); fees+=t['fee']; available=r['settled']
        peak=max(peak,balance); dd=max(dd,1-balance/peak)
    return dict(pnl=balance-2000,trades=trades,wins=wins,fees=fees,drawdown=dd,profit_per_trade=(balance-2000)/trades if trades else None)

def evaluate(rows,frozen):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    blocks=partition(rows)
    # All surrogate forecasts are trained and calibrated strictly before their block.
    training=[]
    for history,block in blocks[:2]:
        training.extend(forecasts(history,block,refit(history)))
    history,validation=blocks[2]
    val=forecasts(history,validation,refit(history))
    cutoff=min(r['observed'] for r in validation)
    x=[]; y=[]
    for r,p,res in training:
        if r['settled']>=cutoff: continue
        t=propose(r,p,2000,.01)
        if t is None: continue
        x.append(feature(r,p,res,t)); y.append(int((t['side']=='yes')==bool(r['outcome'])))
    if len(y)<100 or min(sum(y),len(y)-sum(y))<20: raise ValueError('Insufficient labeled candidate trades')
    model=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=500)).fit(x,y)
    slips=(.01,.03,.05); thresholds=(None,0.,.02,.05)
    vals={k:{str(s):replay(val,model,k,s) for s in slips} for k in thresholds}
    average={k:dict(pnl=sum(v['pnl'] for v in rr.values())/3,trades=sum(v['trades'] for v in rr.values())/3) for k,rr in vals.items()}
    selected=choose(average)
    history,test=blocks[3]
    test=[r for r in test if r['observed']>frozen['training_cutoff']]
    if len(test)<100: raise ValueError('Insufficient post-incumbent-cutoff rows')
    # Transfer the learned gate to the pinned incumbent, not an in-sample incumbent forecast.
    te=forecasts(history,test,frozen['models'])
    base={str(s):replay(te,model,None,s) for s in slips}
    filtered={str(s):replay(te,model,selected,s) for s in slips}
    # Diagnostics only; never select a threshold from test.
    diagnostics={str(k):{str(s):replay(te,model,k,s) for s in slips} for k in thresholds}
    return dict(scope='Exploratory historical meta-labeling; reused 60-second quote proxies, assumed depth and fills; surrogate-to-incumbent transfer',meta_train_candidates=len(y),meta_train_wins=sum(y),validation_markets=len(val),test_markets=len(te),test_start=test[0]['observed'],test_end=test[-1]['observed'],selected_threshold=selected,validation={str(k):v for k,v in vals.items()},validation_average={str(k):v for k,v in average.items()},incumbent=base,filtered=filtered,test_diagnostics_not_for_selection=diagnostics)

if __name__=='__main__':
    from residual import main
    main(evaluator=evaluate,output='meta_report.json')
