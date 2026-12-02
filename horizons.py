"""Milestone 28: matched-time multi-horizon historical research; never submits orders."""
import json,math,time,hashlib
from pathlib import Path
from urllib.parse import urlencode
from urllib.error import HTTPError
from collections import Counter
from information import bars,collect_spot,flow_features,volume_features
from prices import feature
from ml import vector
from integrity import window
from synchronized import features,midpoint,replay,SLIPS
from residual import score,EXPECTED_MODEL
from quotes import fetch_json
from sync_collection import batches

HORIZONS=(12,8,6,4,2)

def anchored(data,asof,opened,strike):
    if opened>=asof or not math.isfinite(strike) or strike<=0: return None
    a=bars(data,opened,2); b=bars(data,asof,1)
    if a is None or b is None: return None
    anchor=(a[0]['close']+a[1]['close'])/2
    price=b[-1]['close']
    if min(anchor,price)<=0: return None
    # Approximate opening reference average from spot endpoints. Remove fixed
    # USD/USDT and venue basis by measuring change from the same spot anchor.
    return [math.log(price/anchor),math.log(price/strike),math.log(anchor/strike)]

def path_context(candles,target,opened):
    lookup={}
    for c in candles:
        t=c['end_period_ts']
        if not opened<t<=target: continue
        if t in lookup: raise ValueError('Duplicate path candle')
        try:
            bid=float(c['yes_bid']['close_dollars']); ask=float(c['yes_ask']['close_dollars'])
            if 0<bid<=ask<1: lookup[t]=((bid+ask)/2,ask-bid)
        except (KeyError,TypeError,ValueError): continue
    times=[target-120,target-60,target]
    if any(t not in lookup for t in times): return None
    a,b,c=[lookup[t] for t in times]
    return [c[0]-a[0],c[0]-b[0],(c[0]-b[0])-(b[0]-a[0]),c[1]-a[1]]

def grouped_splits(rows,archive_end,cutoff):
    r=sorted((x for x in rows if x['observed']<=archive_end),key=lambda x:x['observed'])
    if len(r)<500 or len({x['ticker'] for x in r})!=len(r): raise ValueError('Insufficient or duplicate markets')
    a,b=r[int(.6*len(r))]['observed']-240,r[int(.8*len(r))]['observed']-240
    return ([x for x in r if x['observed']-240<a and x['settled']<a],
            [x for x in r if a<=x['observed']-240<b and x['settled']<b],
            [x for x in r if x['observed']-240>=b and x['observed']-240>cutoff])

def select_horizon(results):
    candidates=[]
    for name,r in results.items():
        if r['gain']<=0 or len(r['scenarios'])!=4: continue
        if any(s['pnl']<=0 or s['trades']<20 for s in r['scenarios']): continue
        candidates.append((min(s['pnl'] for s in r['scenarios']),r['gain'],name))
    return max(candidates)[2] if candidates else None

def fetch_batch(batch):
    times={r['ticker']:int(r['observed'])+480 for r in batch}
    q=urlencode(dict(market_tickers=','.join(times),start_ts=min(times.values())-900,end_ts=max(times.values())-60,period_interval=1))
    time.sleep(2)
    try:
        payload=fetch_json('https://external-api.kalshi.com/trade-api/v2/markets/candlesticks?'+q)
    except HTTPError as exc:
        if exc.code not in (400,404): raise
        detail=exc.read(512).decode(errors='replace')
        if len(batch)>1:
            cut=len(batch)//2
            return {**fetch_batch(batch[:cut]),**fetch_batch(batch[cut:])}
        print('Rejected market',batch[0]['ticker'],exc.code,detail,flush=True)
        return {}
    out={}
    for m in payload['markets']:
        ticker=m['market_ticker']
        if ticker not in times or ticker in out: raise ValueError('Invalid response ticker')
        out[ticker]=m['candlesticks']
    return out

def make_row(r,candles,spot,h):
    close=int(r['observed'])+480; t=close-h*60; opened=close-900
    w=window(candles,t)
    path=path_context(candles,t,opened)
    anchor=anchored(spot,t,opened,r['strike'])
    flow=flow_features(spot,t); volume=volume_features(spot,t)
    bs=bars(spot,t,30)
    if any(v is None for v in (w,path,anchor,flow,volume,bs)): return None
    prices={b['t']:b['close'] for b in bs}
    x=vector(prices,t,r['strike'])
    p=feature(prices,t,r['strike'],h*60)
    if x is None or p is None: return None
    x[0]=p
    return dict(r,observed=t,horizon=h,x=x,**w,extra=anchor+path+flow+volume)

def evaluate(rows,quotes,spot,archive_end,cutoff):
    import numpy as np
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import Ridge,LogisticRegression
    from sklearn.ensemble import HistGradientBoostingRegressor
    tr,va,te=grouped_splits(rows,archive_end,cutoff)
    ext=[r for r in rows if r['observed']>archive_end]
    parts={'train':tr,'validation':va,'test':te,'extension':ext}
    expanded={}; coverage={}
    for h in HORIZONS:
        expanded[h]={}
        for name,rs in parts.items():
            expanded[h][name]={r['ticker']:v for r in rs if (v:=make_row(r,quotes.get(r['ticker'],[]),spot,h)) is not None}
        coverage[str(h)]={k:len(expanded[h][k])/len(rs) if rs else None for k,rs in parts.items()}
    enabled=[h for h in HORIZONS if all(coverage[str(h)][k]>=.95 for k in ('train','validation','test'))]
    if 8 not in enabled or len(enabled)<2: raise ValueError('Insufficient aligned horizons: '+str(coverage))
    matched={k:set.intersection(*(set(expanded[h][k]) for h in enabled)) for k in parts}
    if any(len(matched[k])<.90*len(parts[k]) for k in ('train','validation','test')): raise ValueError('Common horizon coverage below 90%')
    val_results={}; reports={}; stored={}
    def matrix(rs,extra): return [features(r)+(r['extra'] if extra else []) for r in rs]
    for h in enabled:
        sets={k:[expanded[h][k][r['ticker']] for r in parts[k] if r['ticker'] in matched[k]] for k in parts}
        train=sets['train']; val=sets['validation']
        y=np.array([r['outcome'] for r in train]); mm=np.array([midpoint(r['target']) for r in train]); residual=y-mm
        models={}
        for extra in (False,True):
            x=matrix(train,extra)
            for kind,m in [('ridge',make_pipeline(StandardScaler(),Ridge(alpha=50))),('boosted',HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=8,min_samples_leaf=80,l2_regularization=10,random_state=42))]:
                m.fit(x,residual); models[('expanded' if extra else 'base')+'_'+kind]=(m,extra)
        cal=LogisticRegression(C=.1,max_iter=1000).fit([[features(r)[9]] for r in train],y)
        def preds(rs):
            mid=np.array([midpoint(r['target']) for r in rs])
            out={'market':mid.tolist(),'market_calibrated':cal.predict_proba([[features(r)[9]] for r in rs])[:,1].tolist()}
            for k,(m,extra) in models.items():
                delta=np.clip(m.predict(matrix(rs,extra)),-.2,.2)
                for strength in (.25,.5,1.):
                    out[k+'_'+str(strength)]=np.clip(mid+strength*delta,.001,.999).tolist()
            return out
        vp=preds(val); market_brier=score(val,vp['market'])['brier']
        validation={}
        for k,p in vp.items():
            metrics=score(val,p)
            v=dict(**metrics,gain=market_brier-metrics['brier'],scenarios=[replay(val,p,s,l) for s in SLIPS for l in (False,True)])
            validation[k]=v; val_results[str(h)+'m:'+k]=v
        forecast=min(validation,key=lambda k:validation[k]['brier'])
        reports[str(h)]=dict(validation=validation,forecast_best=forecast)
        for k in ('test','extension'):
            rs=sets[k]
            if not rs: reports[str(h)][k]=None; continue
            ps=preds(rs)
            stored[(h,k)]=(rs,ps)
            reports[str(h)][k]=dict(markets=len(rs),metrics={n:score(rs,p) for n,p in ps.items()},forecast_replay={str(s):dict(immediate=replay(rs,ps[forecast],s,False),limit=replay(rs,ps[forecast],s,True)) for s in (.01,.03,.05,.10)})
        print('Completed horizon',h,'validation best',forecast,flush=True)
    selected=select_horizon(val_results)
    result={}
    if selected:
        horizon,name=selected.split('m:'); horizon=int(horizon)
        for k in ('test','extension'):
            if (horizon,k) not in stored: continue
            rs,ps=stored[(horizon,k)]
            result[k]=dict(markets=len(rs),metrics=score(rs,ps[name]),replays={str(s):dict(immediate=replay(rs,ps[name],s,False),limit=replay(rs,ps[name],s,True)) for s in (.01,.03,.05,.10)})
    else:
        result={k:dict(markets=len(matched[k]),trades=0,pnl=0.) for k in ('test','extension')}
    return dict(scope='Exploratory synchronized minute candle proxies; same reused market outcomes, new decision horizons; no promotion',coverage=coverage,enabled_horizons=enabled,counts={k:len(v) for k,v in parts.items()},matched={k:len(v) for k,v in matched.items()},candidate_count=len(val_results),selected_policy=selected,selected_results=result,horizons=reports)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    if len({r['ticker'] for r in rows})!=len(rows): raise ValueError('Duplicate archive markets')
    quotes={}; checkpoint=Path('horizon_quotes.json')
    if checkpoint.exists(): quotes=json.loads(checkpoint.read_text())
    missing=[r for r in rows if r['ticker'] not in quotes]
    for i,batch in enumerate(batches(missing)):
        quotes.update(fetch_batch(batch))
        if i%20==0:
            tmp=checkpoint.with_suffix('.tmp'); tmp.write_text(json.dumps(quotes,separators=(',',':'))); tmp.replace(checkpoint)
            print('Horizon collection',len(quotes),'/',len(rows),flush=True)
    tmp=checkpoint.with_suffix('.tmp'); tmp.write_text(json.dumps(quotes,separators=(',',':'))); tmp.replace(checkpoint)
    spot=collect_spot(int(rows[0]['observed'])-3600,int(rows[-1]['observed'])+360)
    report=evaluate(rows,quotes,spot,archive_end,cutoff)
    Path('horizon_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    print(json.dumps(report,allow_nan=False))

if __name__=='__main__': main()
