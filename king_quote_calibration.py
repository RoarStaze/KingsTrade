"""M56: all-minute lagged quote-only pricing calibration, private offline research.

Existing candle archives are historical proxies, not executable prices, book
depth, publication receipts, queue priority or real fills. No order path.
"""
import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from scipy.special import expit,logit
from scipy.optimize import minimize
from paper import candidate, fee

ROWS_SHA='368b823bd4dde3566b54af94faa61cc113be33dfc150d5b53e82cf322676a7ae'
QUOTES_SHA='90613d2e7a3c39e31355707be64226120d33cb2a05c109232b7f463d1551e53a'

def stamp(s): return datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp()
CAL=stamp('2026-11-01'); TEST=stamp('2026-11-15'); CEILING=stamp('2026-12-03')


def checked(path,sha):
    path=Path(path)
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=sha: raise ValueError('Archive digest mismatch')
    return json.loads(path.read_text())


def quote(c):
    if c is None:return None
    try:
        b=float(c['yes_bid']['close_dollars']);a=float(c['yes_ask']['close_dollars']);lo=float(c['yes_bid']['low_dollars']);hi=float(c['yes_ask']['high_dollars']);qlo=float(c['yes_ask']['low_dollars']);qhi=float(c['yes_bid']['high_dollars'])
        if not all(math.isfinite(x) for x in (a,b,lo,hi,qlo,qhi)) or not 0<b<=a<1 or not 0<=lo<=b<=qhi<=1 or not 0<=qlo<=a<=hi<=1:return None
        return dict(mid=(b+a)/2,ask=a,no=1-b,spread=a-b,worst_yes=hi,worst_no=1-lo,best_yes=qlo,best_no=1-qhi)
    except (ValueError,TypeError,KeyError):return None


def make_features(p,prev,spread,h):
    if not 0<p<1 or not 0<prev<1 or not 0<=spread<1 or not 2<=h<=12: raise ValueError('Invalid causal quote features')
    z=float(logit(p));return [z,z*((h-7)/5),p-prev,z*spread]


def market_windows(r,candles):
    close=r['observed']+480;settled=r['settled']
    if not close<CEILING or not close<=settled<CEILING or r['outcome'] not in (0,1):raise ValueError('Protected, unsettled or invalid market')
    idx={c['end_period_ts']:c for c in candles}
    if len(idx)!=len(candles):raise ValueError('Duplicate candle times')
    obs=[]
    for h in range(12,1,-1):
        at=close-h*60; a=quote(idx.get(at-60)); prev=quote(idx.get(at-120)); future=quote(idx.get(at+60))
        if a is None or prev is None:continue
        p=a['mid'];obs.append(dict(at=at,h=h,p=p,x=make_features(p,prev['mid'],a['spread'],h),ask=a['ask'],no=a['no'],future=future))
    return dict(ticker=r['ticker'],close=close,settled=settled,y=r['outcome'],obs=obs)


def fit(rs,n):
    # Symmetry under YES/NO relabeling: no intercept and signed features.
    x=[];y=[];w=[]
    for r in rs:
        for o in r['obs']:
            x.append(o['x'][:n]);y.append(r['y']);w.append(1/len(r['obs']))
    x=np.array(x); y=np.array(y);w=np.array(w);base=x[:,0]
    scale=np.sqrt(np.average(x*x,axis=0,weights=w));scale=np.where(scale>1e-10,scale,1.);z=x/scale
    def obj(b):
        v=base+z@b
        return float(np.sum(w*(np.logaddexp(0,v)-y*v))+30*(b@b)),z.T@(w*(expit(v)-y))+60*b
    opt=minimize(obj,np.zeros(n),jac=True,method='L-BFGS-B')
    if not opt.success or not np.isfinite(opt.x).all():raise ValueError('Fixed offset fit failed')
    return opt.x,scale


def predicted(o,model):
    if model is None:return o['p']
    b,scale=model;return float(expit(o['x'][0]+np.dot(np.array(o['x'][:len(b)])/scale,b)))


def replay(rs,predict,reserve,screen):
    if reserve not in (.01,.03) or screen not in ('best','worst'):raise ValueError('Unexpected fixed stress scenario')
    balance=peak=2000.;dd=fees=expected=spent=0.;proposals=supported=wins=unknown=0;available=-math.inf;daily=defaultdict(float);counts=Counter();pred_sum=win_sum=qty=0
    for r in rs:
        day=int(r['close']//86400);daily[day]+=0
        for o in r['obs']:
            if o['at']<=available:continue
            q={s:(o[s if s=='no' else 'ask']+reserve-.01,10) for s in ('yes','no')};p=predict(o)
            if not math.isfinite(p) or not 0<=p<=1:raise ValueError('Invalid forecast')
            t=candidate(p,q,balance)
            if not t:continue
            proposals+=1;f=o['future'];side=t['side']
            if f is None:unknown+=1;break
            # Future full-minute candle screens a predetermined hypothetical
            # entry price; even worst quote support is not fill evidence.
            if f[screen+'_'+side]<=t['price']+1e-9:
                won=(side=='yes')==bool(r['y']);net=t['quantity']*int(won)-t['cost'];balance+=net;peak=max(peak,balance);dd=max(dd,peak-balance);fees+=t['fee'];expected+=t['quantity']*t['edge'];spent+=t['cost'];supported+=1;wins+=won;available=r['settled'];daily[day]+=net;counts[o['h']]+=1;qty+=t['quantity'];pred_sum+=t['quantity']*(p if side=='yes' else 1-p);win_sum+=t['quantity']*won
            break
    arr=np.array(list(daily.values()));rng=np.random.default_rng(56);bs=arr[rng.integers(0,len(arr),size=(4000,len(arr)))].sum(axis=1)
    return dict(proposals=proposals,supported=supported,wins=wins,missing=unknown,pnl=round(balance-2000,4),fees=round(fees,4),expected=round(expected,4),spent=round(spent,4),drawdown=round(dd,4),positive_days=int(sum(x>0 for x in arr)),days=len(arr),ci=[float(x) for x in np.quantile(bs,[.025,.975])],supported_horizons=dict(counts),weighted_predicted=pred_sum/qty if qty else None,weighted_actual=win_sum/qty if qty else None)


def quality(rs,model):
    losses=[];diffs=[];edges=[]
    for r in rs:
        if not r['obs']:continue
        losses.append(np.mean([(predicted(o,model)-r['y'])**2 for o in r['obs']]))
        for o in r['obs']:
            p=predicted(o,model);diffs.append(abs(p-o['p']))
            for q,a in ((p,o['ask']),(1-p,o['no'])):
                price=round(a+.01,4)
                if 0<price<1:edges.append(q-price-fee(10,price)/10)
    return dict(market_weighted_brier=float(np.mean(losses)),max_probability_change=float(max(diffs)),max_after_cost_edge=float(max(edges)),positive_net_edges=sum(x>0 for x in edges),examined_side_quotes=len(edges))


def run(rows_path,quotes_path):
    rows=checked(rows_path,ROWS_SHA);quotes=checked(quotes_path,QUOTES_SHA)
    if len(rows)!=6499 or len(quotes)!=6499 or len({r['ticker'] for r in rows})!=6499 or set(quotes)!={r['ticker'] for r in rows}:raise ValueError('Unexpected matched market universe')
    parts=defaultdict(list)
    for r in sorted(rows,key=lambda r:r['observed']):
        close=r['observed']+480;settled=r['settled'];part='train' if close<CAL else 'validation' if close<TEST else 'test'
        if not close<CEILING or not close<=settled<CEILING:raise ValueError('Protected or unverified market time')
        if (part=='train' and settled>=CAL-900) or (part=='validation' and settled>=TEST-900):continue
        parts[part].append(market_windows(r,quotes[r['ticker']]))
    coverage={k:dict(markets=len(v),windows=sum(len(r['obs']) for r in v),missing_all=sum(not r['obs'] for r in v)) for k,v in parts.items()}
    if [coverage[k]['markets'] for k in ('train','validation','test')]!=[3511,1327,1659]:raise ValueError('Unexpected chronological partitions')
    models={'market':None,'symmetric_price':fit(parts['train'],1),'symmetric_path':fit(parts['train'],4)}
    result={'scope':'Reused historical quote proxies with one-minute lag and market-weighted fixed price calibration; no actual orders, fills, independent fresh holdout or promotion.', 'coverage':coverage,'models':{k:None if v is None else [v[0].tolist(),v[1].tolist()] for k,v in models.items()},'results':{},'quality':{},'no_trade':dict(pnl=0.,trades=0),'authorizes_orders':False,'authorizes_promotion':False}
    for part in ('validation','test'):
        result['results'][part]={name:{f'{reserve}:{screen}':replay(parts[part],lambda o,m=model:predicted(o,m),reserve,screen) for reserve in (.01,.03) for screen in ('best','worst')} for name,model in models.items()}
        result['quality'][part]={name:quality(parts[part],model) for name,model in models.items()}
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('rows','quotes','output'):p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    r=run(a.rows,a.quotes)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps(r,indent=2,allow_nan=False))

if __name__=='__main__':main()
