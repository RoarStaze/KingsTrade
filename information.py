"""Milestone 25: new-information ablation on synchronized historical markets."""
import csv,io,json,math,time,hashlib,zipfile
from datetime import datetime,timezone,timedelta
from urllib.parse import urlencode
from urllib.request import urlopen,Request
from urllib.error import HTTPError,URLError
from statistics import mean
from synchronized import features,midpoint,split,replay,choose_policy,SLIPS
from residual import score,EXPECTED_MODEL
from quotes import fetch_json

def parse_kline(k):
    try:
        t=int(k[0]); end=int(k[6]); unit=1000000 if t>=10**15 else 1000
        if t%(60*unit) or end!=t+60*unit-1: return None
        close,high,low,volume,buy=map(float,(k[4],k[2],k[3],k[5],k[9])); trades=int(k[8])
        if not all(math.isfinite(v) for v in (close,high,low,volume,buy)) or not 0<low<=close<=high or not 0<=buy<=volume or trades<0: return None
        return dict(t=t//unit,end=t//unit+60,close=close,high=high,low=low,volume=volume,buy=buy,trades=trades)
    except (ValueError,TypeError,IndexError,OverflowError): return None

def bars(data,asof,n):
    end=int(asof//60)*60
    out=[data.get(t) for t in range(end-n*60,end,60)]
    if any(b is None or b['end']!=t+60 or b['end']>asof for t,b in zip(range(end-n*60,end,60),out)): return None
    return out

def imbalance(bs):
    v=sum(b['volume'] for b in bs)
    return 2*sum(b['buy'] for b in bs)/v-1 if v>0 else 0.

def flow_features(data,asof):
    b=bars(data,asof,30)
    if b is None: return None
    return [imbalance(b[-n:]) for n in (1,5,15,30)]+[imbalance(b[-5:])-imbalance(b[:-5])]

def volume_features(data,asof):
    b=bars(data,asof,30)
    if b is None: return None
    recent=b[-5:]; prior=b[:-5]
    def ratio(key): return math.log1p(mean(x[key] for x in recent))-math.log1p(mean(x[key] for x in prior))
    def rv(bs): return math.sqrt(sum(math.log(y['close']/x['close'])**2 for x,y in zip(bs,bs[1:])))
    return [ratio('volume'),ratio('trades'),mean(math.log(x['high']/x['low']) for x in recent),rv(recent),rv(b),rv(recent)/max(rv(b),1e-9)]

def basis_features(spot,futures,asof):
    a=bars(spot,asof,30); b=bars(futures,asof,30)
    if a is None or b is None: return None
    basis=[math.log(y['close']/x['close']) for x,y in zip(a,b)]
    return [basis[-1],mean(basis[-5:]),basis[-1]-basis[-6],basis[-1]-basis[-16],imbalance(b[-5:]),imbalance(b[-15:]),imbalance(b[-5:])-imbalance(a[-5:])]

def cross_features(spot,coinbase,asof):
    end=int(asof//300)*300; values=[]
    for e in (end,end-300,end-600):
        c=coinbase.get(e-300); s=spot.get(e-60)
        if c is None or s is None or s['end']!=e or not math.isfinite(c) or c<=0: return None
        values.append(math.log(c/s['close']))
    return [values[0],values[0]-values[1],values[0]-values[2]]

def eligible_group(rows,key):
    return bool(rows) and sum(r.get(key) is not None for r in rows)/len(rows)>=.98

def merge(data,b):
    if b is None: return
    t=b['t']
    if t in data and data[t]!=b: raise ValueError('Conflicting duplicate candle')
    data[t]=b

def collect_spot(start,stop):
    data={}
    for t in range(start,stop,60000):
        q=urlencode(dict(symbol='BTCUSDT',interval='1m',startTime=t*1000,endTime=min(t+60000,stop)*1000-1,limit=1000))
        for k in fetch_json('https://data-api.binance.vision/api/v3/klines?'+q): merge(data,parse_kline(k))
        time.sleep(.2)
    return data

def collect_futures(start,stop):
    data={}; missing=[]
    day=datetime.fromtimestamp(start,timezone.utc).date(); last=datetime.fromtimestamp(stop-1,timezone.utc).date()
    while day<=last:
        name=f'BTCUSDT-1m-{day.isoformat()}'
        url='https://data.binance.vision/data/futures/um/daily/klines/BTCUSDT/1m/'+name+'.zip'
        try:
            with urlopen(url,timeout=30) as resp: raw=resp.read()
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                files=[n for n in z.namelist() if n.endswith('.csv')]
                if len(files)!=1: raise ValueError('Unexpected archive structure')
                with z.open(files[0]) as f:
                    for k in csv.reader(io.TextIOWrapper(f,encoding='utf-8')):
                        b=parse_kline(k)
                        if b and start<=b['t']<stop: merge(data,b)
        except (HTTPError,URLError,TimeoutError,zipfile.BadZipFile) as exc:
            missing.append(dict(day=day.isoformat(),reason=str(exc))); print('Futures unavailable',day,str(exc),flush=True)
            if isinstance(exc,HTTPError) and exc.code in (403,451): break
        day+=timedelta(days=1); time.sleep(.2)
    return data,missing

def collect_coinbase(start,stop):
    data={}; missing=[]; start=start//300*300
    for t in range(start,stop,300*290):
        e=min(t+300*290,stop)
        iso=lambda v:datetime.fromtimestamp(v,timezone.utc).isoformat()
        q=urlencode(dict(start=iso(t),end=iso(e),granularity=300))
        try:
            raw=fetch_json('https://api.exchange.coinbase.com/products/BTC-USD/candles?'+q)
            for k in raw:
                ts=int(k[0]); close=float(k[4])
                if t<=ts and ts+300<=e and ts%300==0 and math.isfinite(close) and close>0:
                    if ts in data and data[ts]!=close: raise ValueError('Conflicting Coinbase candle')
                    data[ts]=close
        except (HTTPError,URLError,TimeoutError) as exc:
            missing.append(dict(start=t,end=e,reason=str(exc))); print('Coinbase unavailable',t,str(exc),flush=True)
            if isinstance(exc,HTTPError) and exc.code in (403,451): break
        time.sleep(.25)
    return data,missing

def enrich(rows,spot,futures,coinbase):
    return [dict(r,flow=flow_features(spot,r['observed']),volume=volume_features(spot,r['observed']),basis=basis_features(spot,futures,r['observed']),cross=cross_features(spot,coinbase,r['observed'])) for r in rows]

def evaluate(rows,archive_end,cutoff):
    import numpy as np
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import Ridge,LogisticRegression
    from sklearn.ensemble import HistGradientBoostingRegressor
    archive=[r for r in rows if r['observed']<=archive_end]
    train,val,test=split(archive)
    test=[r for r in test if r['observed']>cutoff]
    extension=[r for r in rows if r['observed']>archive_end]
    splits={'train':train,'validation':val,'test':test,'extension':extension}
    keys=('flow','volume','basis','cross')
    coverage={k:{name:sum(r[k] is not None for r in rs)/len(rs) if rs else None for name,rs in splits.items()} for k in keys}
    enabled=[k for k in keys if all(eligible_group(rs,k) for rs in (train,val,test))]
    if not all(k in enabled for k in ('flow','volume')): raise ValueError('Mandatory spot features below 98% coverage')
    # Common cohort for every ablation, with boundaries fixed before feature coverage checks.
    cohorts={name:[r for r in rs if all(r[k] is not None for k in enabled)] for name,rs in splits.items()}
    if any(len(cohorts[k])<.95*len(splits[k]) for k in ('train','validation','test')): raise ValueError('Combined coverage below 95%')
    train,val,test,extension=[cohorts[k] for k in ('train','validation','test','extension')]
    groups={'base':(),**{k:(k,) for k in enabled},'all':tuple(enabled)}
    for k in enabled: groups['without_'+k]=tuple(v for v in enabled if v!=k)
    def matrix(rs,group): return [features(r)+[v for k in group for v in r[k]] for r in rs]
    mids=lambda rs:np.array([midpoint(r['target']) for r in rs])
    y=np.array([r['outcome'] for r in train]); residual=y-mids(train)
    models={}
    for name,group in groups.items():
        x=matrix(train,group)
        for method,m in [('ridge',make_pipeline(StandardScaler(),Ridge(alpha=50))),('boosted',HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=8,min_samples_leaf=80,l2_regularization=10,random_state=42))]:
            m.fit(x,residual)
            models[name+'_'+method]=(m,group)
    calibrator=LogisticRegression(C=.1,max_iter=1000).fit([[features(r)[9]] for r in train],y)
    def predictions(rs):
        mm=mids(rs); out={'market':mm.tolist(),'market_calibrated':calibrator.predict_proba([[features(r)[9]] for r in rs])[:,1].tolist()}
        for name,(m,g) in models.items():
            d=np.clip(m.predict(matrix(rs,g)),-.2,.2)
            for strength in (.25,.5,1.):
                out[name+'_'+str(strength)]=np.clip(mm+strength*d,.001,.999).tolist()
        return out
    vp=predictions(val)
    validation={k:dict(**score(val,p),scenarios=[replay(val,p,s,l) for s in SLIPS for l in (False,True)]) for k,p in vp.items()}
    selected=choose_policy(validation,validation['market']['brier'])
    forecast_best=min(validation,key=lambda k:validation[k]['brier'])
    group_best={g:min((k for k in vp if k.startswith(g+'_ridge_') or k.startswith(g+'_boosted_')),key=lambda k:validation[k]['brier']) for g in groups}
    def compare(rs):
        if not rs: return None
        ps=predictions(rs); ps['selected_policy']=ps[selected] if selected else [None]*len(rs)
        report=dict(markets=len(rs),metrics={k:score(rs,p) for k,p in ps.items() if p[0] is not None},replays={})
        for k in sorted(set(['market','market_calibrated','selected_policy',forecast_best,*group_best.values()])):
            report['replays'][k]={str(s):dict(immediate=replay(rs,ps[k],s,False),limit=replay(rs,ps[k],s,True)) for s in (.01,.03,.05,.10)}
        return report
    return dict(scope='Exploratory synchronized candle proxies; reused archive, assumed depth, no verified fills or promotion',coverage=coverage,enabled_groups=enabled,excluded_groups=[k for k in keys if k not in enabled],original_counts={k:len(v) for k,v in splits.items()},matched_counts={k:len(v) for k,v in cohorts.items()},candidate_count=len(vp),forecast_best=forecast_best,group_best=group_best,selected_policy=selected,validation=validation,test=compare(test),extension=compare(extension))

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen model digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    if len({(r['ticker'],r['observed']) for r in rows})!=len(rows): raise ValueError('Duplicate synchronized row')
    start=int(rows[0]['observed']//60)*60-3600; stop=int(rows[-1]['observed'])
    spot=collect_spot(start,stop); print('Spot minutes',len(spot),flush=True)
    futures,fmiss=collect_futures(start,stop); print('Futures minutes',len(futures),flush=True)
    coinbase,cmiss=collect_coinbase(start,stop); print('Coinbase buckets',len(coinbase),flush=True)
    enriched=enrich(rows,spot,futures,coinbase)
    with open('information_rows.json','w') as f: json.dump(enriched,f,allow_nan=False)
    result=evaluate(enriched,archive_end,cutoff)
    result.update(source_counts=dict(spot=len(spot),futures=len(futures),coinbase=len(coinbase)),source_errors=dict(futures=fmiss,coinbase=cmiss))
    with open('information_report.json','w') as f: json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result,allow_nan=False))

if __name__=='__main__': main()
