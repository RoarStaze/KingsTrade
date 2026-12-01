import json, random, statistics, math
from value_replay import fee

def audit(quotes,predictions):
    by={}
    for q in quotes:
        t=q['observed']
        if t in by or not 0<t-q['quote_ts']<=60 or not all(0<q[k]<1 for k in ('up_ask','down_ask')) or q['up_ask']+q['down_ask']<1-1e-9: raise ValueError('Invalid quote')
        by[t]=q
    rows=[]; seen=set()
    for p in predictions:
        t=p['observed']
        if t in seen or not t<p['settled'] or not 0<=p['p']<=1 or p['outcome'] not in (0,1): raise ValueError('Invalid prediction')
        seen.add(t)
        if t in by: rows.append(dict(p,**{k:by[t][k] for k in ('up_ask','down_ask','quote_ts')}))
    return sorted(rows,key=lambda r:r['observed'])

def run(rows,slip,fill,cap,seed):
    rng=random.Random(seed); balance=peak=2000.; dd=0.; trades=wins=0; available=-math.inf
    for r in rows:
        if r['observed']<available: continue
        candidates=[]
        for side,prob,ask in [(1,r['p'],r['up_ask']),(0,1-r['p'],r['down_ask'])]:
            price=round(ask+slip,4)
            if not 0<price<1: continue
            unit=price+.07*price*(1-price); edge=prob-unit
            if edge<.05: continue
            budget=balance*min(.02,.25*edge/(1-unit))
            n=min(cap,math.floor(budget/unit))
            while n>0 and n*price+fee(n,price)>budget: n-=1
            if n and prob-price-fee(n,price)/n>=.05: candidates.append((prob-price-fee(n,price)/n,side,n,price))
        if not candidates or rng.random()>=fill: continue
        _,side,n,price=max(candidates)
        won=int(side==r['outcome']); balance+=n*(won-price)-fee(n,price)
        trades+=1; wins+=won; available=r['settled']; peak=max(peak,balance); dd=max(dd,1-balance/peak)
    return dict(net_pnl=balance-2000,trades=trades,wins=wins,drawdown=dd)

def main():
    rows=audit(json.load(open('quotes.json')),json.load(open('predictions.json')))
    if not rows: raise ValueError('No matches')
    scenarios=[]
    for slip in (.01,.03,.05,.10,.15):
        for fill in (1,.75,.5,.25):
            for cap in (1,10,100):
                results=[run(rows,slip,fill,cap,s) for s in range(30)]
                pnl=sorted(r['net_pnl'] for r in results)
                scenarios.append(dict(slippage=slip,fill=fill,cap=cap,median_pnl=statistics.median(pnl),min_pnl=pnl[0],positive_runs=sum(x>0 for x in pnl),median_trades=statistics.median(r['trades'] for r in results),worst_drawdown=max(r['drawdown'] for r in results)))
    report=dict(matched=len(rows),quote_age_seconds=dict(min=min(r['observed']-r['quote_ts'] for r in rows),max=max(r['observed']-r['quote_ts'] for r in rows)),model_brier=statistics.mean((r['p']-r['outcome'])**2 for r in rows),market_mid_brier=statistics.mean(((r['up_ask']+1-r['down_ask'])/2-r['outcome'])**2 for r in rows),scenarios=scenarios,scope='Historical sensitivity only; random fills independent of outcomes; no verified liquidity or fresh holdout')
    with open('stress_report.json','w') as f: json.dump(report,f,indent=2)
    print(json.dumps(report))
if __name__=='__main__': main()
