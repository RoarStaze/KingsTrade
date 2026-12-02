"""Timestamped snapshot research; no execution decisions."""
import math
VERSION='micro-v1'
KEYS=('weighted_mid','imbalance1','imbalance5','mid_change','spread_change','depth_change','imbalance_change','momentum3','acceleration','vol_ratio')

def snapshot(raw, request, received):
    if not all(math.isfinite(v) for v in (request,received)) or not 0<=received-request<=2: raise ValueError('Slow snapshot')
    b=raw['orderbook_fp']
    def levels(side):
        a=[(float(p),float(q)) for p,q in b[side+'_dollars']]
        if not a or any(not math.isfinite(p) or not math.isfinite(q) or not 0<p<1 or q<=0 for p,q in a) or len({p for p,q in a})!=len(a): raise ValueError('Bad levels')
        return sorted(a,reverse=True)[:5]
    y,n=levels('yes'),levels('no'); bid,yq=y[0]; nb,nq=n[0]; ask=1-nb
    if bid>ask+1e-9: raise ValueError('Crossed book')
    sy,sn=sum(q for p,q in y),sum(q for p,q in n)
    return dict(request=request,time=received,yes=y,no=n,mid=(bid+ask)/2,spread=max(0,ask-bid),weighted_mid=(ask*yq+bid*nq)/(yq+nq),imbalance1=(yq-nq)/(yq+nq),imbalance5=(sy-sn)/(sy+sn),depth=sy+sn)

def features(prior, final, target, x):
    if any(not target-65<=s['request']<=s['time']<target for s in prior): return None
    a=sorted(prior,key=lambda s:s['time'])
    if len(a)<3 or len({s['time'] for s in a})!=len(a) or a[-1]['time']-a[0]['time']<20 or target-a[-1]['time']>20 or not target<=final['request']<=final['time']<=target+15: return None
    first,last=a[0],a[-1]
    f=dict(count=len(a),weighted_mid=final['weighted_mid'],imbalance1=final['imbalance1'],imbalance5=last['imbalance5'],mid_change=final['mid']-first['mid'],spread_change=final['spread']-first['spread'],depth_change=math.log(last['depth']/first['depth']),imbalance_change=last['imbalance5']-first['imbalance5'],momentum3=float(x[3]),acceleration=float(x[3]/3-(x[4]-x[3])/2),vol_ratio=float(x[7]/x[2]) if x[2]>0 else 1.)
    return f if all(math.isfinite(v) for v in f.values()) else None

def paired(events, asof=math.inf):
    ds={}; seen=set(); rows=[]
    for e in events:
        if e['event']=='decision':
            if e['ticker'] in ds: raise ValueError('Duplicate decision')
            ds[e['ticker']]=e
        elif e['event']=='settlement':
            t=e['ticker']; d=ds[t]
            if t in seen or not d['time']<d['close']<=e['time'] or e['result'] not in ('yes','no'): raise ValueError('Invalid settlement')
            seen.add(t)
            if d.get('micro',{}).get('version')==VERSION and e['time']<asof: rows.append((d,int(e['result']=='yes')))
    return rows

def forecast(events,p,mid,f,asof):
    if not all(math.isfinite(v) and 0<=v<=1 for v in (p,mid,f['weighted_mid'])): raise ValueError('Bad probability')
    def vector(p,mid,f): return [p,mid]+[f[k] for k in KEYS]
    rows=paired(events,asof); base=(p+f['weighted_mid'])/2; pred=base; mode='weighted_mid_blend'
    if len(rows)>=200 and min(sum(y for d,y in rows),sum(1-y for d,y in rows))>=20:
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        from sklearn.linear_model import LogisticRegression
        model=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=500))
        model.fit([vector(d['p'],d['mid'],d['micro']['features']) for d,y in rows],[y for d,y in rows])
        pred=float(model.predict_proba([vector(p,mid,f)])[0,1]); mode='regularized_logistic'
    return dict(version=VERSION,probability=pred,baseline=base,mode=mode,training_count=len(rows),features=f)

def report(events):
    rows=paired(events); n=len(rows)
    models={'frozen':lambda d:d['p'],'market':lambda d:d['mid'],'weighted_mid_blend':lambda d:d['micro']['baseline'],'micro':lambda d:d['micro']['probability']}
    return dict(n=n,learned_n=sum(d['micro']['mode']=='regularized_logistic' for d,y in rows),brier={k:sum((fn(d)-y)**2 for d,y in rows)/n if n else None for k,fn in models.items()})

def markdown(events):
    r=report(events); lines=['# Microstructure shadow research','','No effect on paper decisions.',f"Paired settlements: {r['n']} / 1,000",f"Learned-model settlements: {r['learned_n']}",'','| Predictor | Brier |','|---|---:|']
    for k,v in r['brier'].items(): lines.append(f'| {k} | {v:.5f} |' if v is not None else f'| {k} | — |')
    return '\n'.join(lines+['','Research only. No automatic promotion.',''])
