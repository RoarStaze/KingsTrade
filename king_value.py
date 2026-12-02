"""King-inspired conditional value research; historical paper simulation only."""
import json,math,hashlib
from pathlib import Path
from collections import defaultdict,Counter
from statistics import mean
from paper import fee,settle
from horizons import anchored,path_context,grouped_splits
from information import bars,collect_spot,flow_features,volume_features
from prices import feature
from ml import vector
from synchronized import features,midpoint
from integrity import window
from residual import EXPECTED_MODEL
from structural import paired_ci

HORIZONS=tuple(range(12,1,-1))
MARGINS=(.01,.03,.05)
SLIPS=(.01,.03)

def quote_at(candles,t):
    cs=[c for c in candles if c['end_period_ts']==t]
    if len(cs)>1: raise ValueError('Duplicate candle')
    if not cs: return None
    try:
        b=float(cs[0]['yes_bid']['close_dollars']); a=float(cs[0]['yes_ask']['close_dollars'])
        if 0<b<=a<1: return dict(ts=t,yes=a,no=round(1-b,4))
    except (ValueError,TypeError,KeyError): pass
    return None

def checkpoint(r,candles,spot,h):
    close=int(r['observed'])+480; t=close-h*60; opened=close-900
    early=quote_at(candles,t-60); target=quote_at(candles,t)
    anchor=anchored(spot,t,opened,r['strike']); path=path_context(candles,t,opened)
    flow=flow_features(spot,t); vol=volume_features(spot,t); bs=bars(spot,t,30)
    if any(v is None for v in (early,target,anchor,path,flow,vol,bs)): return None
    prices={b['t']:b['close'] for b in bs}
    x=vector(prices,t,r['strike']); p=feature(prices,t,r['strike'],h*60)
    if x is None or p is None: return None
    x[0]=p
    # Later candle is used ONLY to screen counterfactual execution, not to build features.
    w=window(candles,t)
    return dict(r,observed=t,horizon=h,x=x,early=early,target=target,next=w['next'] if w else None,extra=anchor+path+flow+vol)

def entry(r,p,penalty,balance,slip,margin,side_penalties=None):
    if not math.isfinite(p) or not 0<=p<=1 or not math.isfinite(balance) or balance<=0: return None
    options=[]
    for side,raw in [('yes',p),('no',1-p)]:
        adjustment=penalty if side_penalties is None else side_penalties.get(side)
        if adjustment is None or not math.isfinite(adjustment) or adjustment<0: continue
        prob=max(0.,raw-adjustment)
        price=round(r['target'][side]+slip,4)
        if not 0<price<1: continue
        approximate=price+.07*price*(1-price)
        if prob-approximate<margin: continue
        for n in range(10,0,-1):
            f=fee(n,price); cost=n*price+f; unit=cost/n; edge=prob-unit
            if unit>=1 or edge<margin: continue
            budget=balance*min(.02,.25*edge/(1-unit))
            if cost<=budget and cost<=balance:
                options.append(dict(side=side,price=price,quantity=n,fee=f,cost=cost,edge=edge,raw_probability=raw,conservative_probability=prob)); break
    return max(options,key=lambda x:(x['edge'],x['side']),default=None)

def bucket(r,p,side):
    raw=p if side=='yes' else 1-p
    ask=r['target'][side]; edge=raw-ask-.01-.07*ask*(1-ask)
    price_band=min(4,int(ask*5))
    edge_band=0 if edge<.02 else 1 if edge<.05 else 2
    horizon_band=0 if r['horizon']>=8 else 1 if r['horizon']>=5 else 2
    return (price_band,edge_band,horizon_band)

def calibration(rows,ps):
    # Independent calibration period. One mean error per market per bucket; then
    # a day-block interval so repeated checkpoints do not pretend to be independent.
    groups=defaultdict(lambda:defaultdict(list)); times={}
    for r,p in zip(rows,ps):
        for side,prob,y in [('yes',p,r['outcome']),('no',1-p,1-r['outcome'])]:
            k=bucket(r,p,side); groups[k][r['ticker']].append(y-prob); times[r['ticker']]=r['observed']
    out={}
    for k,g in groups.items():
        if len(g)<60: continue
        rs=[dict(observed=times[t]) for t in g]; values=[mean(v) for v in g.values()]
        ci=paired_ci(rs,values)
        if ci['days']<5: continue
        out[k]=dict(penalty=max(0.,-ci['low']),markets=len(g),mean_error=ci['mean'],low=ci['low'],high=ci['high'],days=ci['days'])
    return out

def scan(rows,ps,cal,slip,margin,limit,allowed=None):
    if len(rows)!=len(ps): raise ValueError('Prediction mismatch')
    balance=peak=2000.; drawdown=0.; available=-math.inf; used=set(); entries=[]; proposed=missing=rejected=0
    daily=defaultdict(float)
    for r,p in sorted(zip(rows,ps),key=lambda v:(v[0]['observed'],v[0]['ticker'])):
        daily[int(r['observed']//86400)]+=0.
        if r['ticker'] in used or r['observed']<=available: continue
        penalties=None if cal is None else {s:cal.get(bucket(r,p,s),{}).get('penalty') for s in ('yes','no')}
        t=entry(r,p,0.,balance,slip,margin,penalties)
        if t is None or (allowed is not None and not allowed(t)): continue
        used.add(r['ticker']); proposed+=1
        # First qualified proposal only. No choosing a later, better price in hindsight.
        if limit:
            if r.get('next') is None: missing+=1; continue
            if r['next'][t['side']+'_worst']>t['price']+1e-9: rejected+=1; continue
        won=int(bool(r['outcome'])==(t['side']=='yes'))
        pnl=settle(t,'yes' if r['outcome'] else 'no')
        balance+=pnl; peak=max(peak,balance); drawdown=max(drawdown,1-balance/peak)
        available=r['settled']
        entries.append(dict(ticker=r['ticker'],observed=r['observed'],horizon=r['horizon'],**t,won=won,pnl=pnl))
        daily[int(r['observed']//86400)]+=pnl
    cost=sum(t['cost'] for t in entries); quantity=sum(t['quantity'] for t in entries)
    profit=sum(t['pnl'] for t in entries); days=len(daily)
    ci=paired_ci([dict(observed=k*86400) for k in daily],list(daily.values())) if days else dict(low=0.,high=0.)
    def breakdown(key):
        g=defaultdict(list)
        for t in entries: g[key(t)].append(t)
        return {str(k):dict(trades=len(v),wins=sum(t['won'] for t in v),contracts=sum(t['quantity'] for t in v),cost=sum(t['cost'] for t in v),pnl=sum(t['pnl'] for t in v),mean_probability=mean(t['raw_probability'] for t in v),win_rate=mean(t['won'] for t in v),expected=sum(t['quantity']*t['raw_probability']-t['cost'] for t in v)) for k,v in sorted(g.items())}
    return dict(pnl=profit,trades=len(entries),proposed=proposed,missing=missing,rejected=rejected,wins=sum(t['won'] for t in entries),contracts=quantity,fees=sum(t['fee'] for t in entries),cost=cost,roi=profit/cost if cost else 0.,drawdown=drawdown,days=days,ci_low=ci['low'],ci_high=ci['high'],expected=sum(t['quantity']*t['raw_probability']-t['cost'] for t in entries),by_price=breakdown(lambda t:min(4,int(t['price']*5))),by_edge=breakdown(lambda t:int(t['edge']/.05)),by_horizon=breakdown(lambda t:t['horizon']),entries=entries)

def select(results):
    eligible=[]
    for name,v in results.items():
        s=v['scenarios']
        if len(s)!=4 or any(r['trades']<20 or r['pnl']<=0 or r['roi']<=0 or r['ci_low']<=0 or r['days']<5 for r in s): continue
        eligible.append((min(r['roi'] for r in s),min(r['pnl'] for r in s),name))
    return max(eligible)[2] if eligible else None

def evaluate(rows,quotes,spot,archive_end,cutoff,segments=False):
    import numpy as np
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import Ridge,LogisticRegression
    from sklearn.ensemble import HistGradientBoostingRegressor
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    fit=[r for r in train if r['settled']<boundary and r['observed']-240<boundary]
    cal=[r for r in train if r['observed']-240>=boundary]
    parts={'fit':fit,'calibration':cal,'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    expanded={}; coverage={}
    for k,rs in parts.items():
        v=[x for r in rs for h in HORIZONS if (x:=checkpoint(r,quotes.get(r['ticker'],[]),spot,h)) is not None]
        expanded[k]=sorted(v,key=lambda r:r['observed'])
        coverage[k]=dict(markets=len(rs),matched_markets=len({r['ticker'] for r in v}),checkpoints=len(v),per_horizon=dict(Counter(r['horizon'] for r in v)))
        if k!='extension' and (len(rs)<100 or coverage[k]['matched_markets']<.95*len(rs) or len(v)<.85*len(rs)*len(HORIZONS)): raise ValueError('Insufficient causal quote coverage '+k+': '+str(coverage[k]))
    def matrix(rs):
        return [features(r)+r['extra']+[r['horizon']/15.] for r in rs]
    f=expanded['fit']; x=matrix(f); mm=np.array([midpoint(r['target']) for r in f]); y=np.array([r['outcome'] for r in f])
    counts=Counter(r['ticker'] for r in f); weights=np.array([1/counts[r['ticker']] for r in f]); weights*=len(weights)/weights.sum()
    ridge=make_pipeline(StandardScaler(),Ridge(alpha=50))
    ridge.fit(x,y-mm,ridge__sample_weight=weights)
    boost=HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=8,min_samples_leaf=150,l2_regularization=20,random_state=42).fit(x,y-mm,sample_weight=weights)
    # Direct fair-value learner with market-relative features; regularized.
    direct=make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=1000))
    direct.fit(x,y,logisticregression__sample_weight=weights)
    def predict(rs):
        x=matrix(rs); mm=np.array([midpoint(r['target']) for r in rs])
        out={'market':mm.tolist()}
        for name,m in [('ridge',ridge),('boost',boost)]:
            delta=np.clip(m.predict(x),-.25,.25)
            for s in (.5,1.): out[name+'_'+str(s)]=np.clip(mm+s*delta,.001,.999).tolist()
        out['direct']=direct.predict_proba(x)[:,1].tolist()
        return out
    predictions={k:predict(rs) for k,rs in expanded.items() if rs}
    correction={name:calibration(expanded['calibration'],p) for name,p in predictions['calibration'].items() if name!='market'}
    policies=[(name,mode,m) for name in correction for mode in ('raw','conservative') for m in MARGINS]
    def scenarios(k,policy):
        name,mode,margin=policy
        rs=expanded[k]; ps=predictions[k][name]; c=correction[name] if mode=='conservative' else None
        return [scan(rs,ps,c,s,margin,l) for s in SLIPS for l in (False,True)]
    def compact(rs): return [{k:v for k,v in r.items() if k!='entries'} for r in rs]
    validation={}; index={}
    for policy in policies:
        key=':'.join(map(str,policy)); index[key]=policy
        validation[key]=dict(scenarios=compact(scenarios('validation',policy)))
    chosen=select(validation)
    result={}
    for k in ('test','extension'):
        if k not in predictions: result[k]=None; continue
        result[k]=dict(selected=compact(scenarios(k,index[chosen])) if chosen else None,market=compact([scan(expanded[k],predictions[k]['market'],None,s,.01,l) for s in SLIPS for l in (False,True)]))
    report=dict(scope='King-inspired conditional EV; historical quote proxies only; no verified depth/fills; no promotion',coverage=coverage,policies=len(policies),calibration_buckets={k:{str(b):v for b,v in c.items()} for k,c in correction.items()},selected_policy=chosen,validation=validation,results=result)
    if segments:
        from king_segments import learn_segments,permits
        segment_rules={}
        segment_validation={}
        segment_index={}
        def segment_scenarios(part,name,margin,allowed):
            rs=expanded[part]; ps=predictions[part][name]
            return [scan(rs,ps,None,s,margin,l,allowed=lambda t:permits(allowed,t)) for s in SLIPS for l in (False,True)]
        for name in correction:
            for margin in MARGINS:
                key=name+':segments:'+str(margin)
                allowed=learn_segments(expanded['calibration'],predictions['calibration'][name],margin)
                segment_rules[key]={str(k):v for k,v in allowed.items()}
                segment_index[key]=(name,margin,allowed)
                segment_validation[key]=dict(scenarios=compact(segment_scenarios('validation',name,margin,allowed)))
        selected=select(segment_validation)
        selected_results={}
        for part in ('test','extension'):
            if part not in predictions: selected_results[part]=None; continue
            if selected:
                name,margin,allowed=segment_index[selected]
                selected_results[part]=compact(segment_scenarios(part,name,margin,allowed))
            else:
                selected_results[part]=dict(trades=0,pnl=0.,reason='No qualifying segmented policy')
        report['segment_research']=dict(scope='Separate calibration-period segment allowlists; test never selects; exploratory not multiplicity-adjusted',policies=len(segment_index),rules=segment_rules,validation=segment_validation,selected_policy=selected,results=selected_results)
    return report

def main():
    import joblib,argparse
    parser=argparse.ArgumentParser(); parser.add_argument('--segments',action='store_true'); args=parser.parse_args()
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    quotes=json.load(open('horizon_quotes.json'))
    spot=collect_spot(int(rows[0]['observed'])-3600,int(rows[-1]['observed'])+360)
    report=evaluate(rows,quotes,spot,archive_end,cutoff,segments=args.segments)
    Path('king_value_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    rank=sorted(report['validation'],key=lambda k:min(s['roi'] for s in report['validation'][k]['scenarios']),reverse=True)
    print(json.dumps(dict(scope=report['scope'],coverage=report['coverage'],policies=report['policies'],selected_policy=report['selected_policy'],calibration_bucket_counts={k:len(v) for k,v in report['calibration_buckets'].items()},validation_top=[dict(name=k,scenarios=[{n:s[n] for n in ('trades','pnl','roi','ci_low','missing','rejected')} for s in report['validation'][k]['scenarios']]) for k in rank[:5]],results=report['results']),allow_nan=False))

    if args.segments:
        s=report['segment_research']
        print(json.dumps(dict(segment_research=dict(policies=s['policies'],selected_policy=s['selected_policy'],rules=s['rules'],validation={k:[{n:r[n] for n in ('trades','pnl','roi','ci_low','missing','rejected')} for r in v['scenarios']] for k,v in s['validation'].items()},results=s['results'])),allow_nan=False))

if __name__=='__main__': main()
