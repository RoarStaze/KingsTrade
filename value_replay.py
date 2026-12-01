import json
from decimal import Decimal, ROUND_CEILING
from math import floor

def fee(n,price):
    p=Decimal(str(price))
    return float((Decimal('7')*n*p*(1-p)).to_integral_value(rounding=ROUND_CEILING)/100)

def simulate(rows,edge=.05,fraction=.02,kelly=False,slippage=.01):
    balance=peak=2000.; dd=fees=ev=0.; wins=trades=streak=longest=0
    available=-float('inf')
    for r in sorted(rows,key=lambda r:r['observed']):
        if r['observed']<available: continue
        candidates=[]
        for prob,ask,y in [(r['p'],r['up_ask'],r['outcome']),(1-r['p'],r['down_ask'],1-r['outcome'])]:
            price=round(ask+slippage,4)
            if not 0<price<1: continue
            unit=price+.07*price*(1-price)
            net=prob-unit
            if net<edge: continue
            f=min(.02,fraction*net/(1-unit)) if kelly else fraction
            budget=balance*f
            n=min(100,floor(budget/unit))
            while n>0 and n*price+fee(n,price)>budget: n-=1
            if n and prob-price-fee(n,price)/n>=edge:
                candidates.append((prob-price-fee(n,price)/n,n,price,y))
        if not candidates: continue
        e,n,price,y=max(candidates)
        cost=fee(n,price)
        balance+=n*(y-price)-cost
        fees+=cost; ev+=n*e; trades+=1; wins+=y
        streak=0 if y else streak+1; longest=max(longest,streak)
        peak=max(peak,balance); dd=max(dd,1-balance/peak)
        available=r['settled']
    return dict(ending_balance=balance,net_pnl=balance-2000,roi=balance/2000-1,trades=trades,wins=wins,fees=fees,expected_profit=ev,max_settled_drawdown=dd,longest_losing_streak=longest)

def main():
    quotes=json.load(open('quotes.json')); predictions=json.load(open('predictions.json'))
    bytime={}
    for q in quotes:
        if q['observed'] in bytime: raise ValueError('Ambiguous quote timestamp')
        if 0<q['observed']-q['quote_ts']<=60: bytime[q['observed']]=q
    if len({r['observed'] for r in predictions})!=len(predictions): raise ValueError('Ambiguous prediction timestamp')
    rows=[dict(r,**{k:bytime[r['observed']][k] for k in ('up_ask','down_ask')}) for r in predictions if r['observed'] in bytime]
    if not rows: raise ValueError('No matching quotes')
    results=[]
    for e in (.02,.03,.05,.07,.10):
        for f,k in ((.005,False),(.01,False),(.02,False),(.125,True),(.25,True)):
            for s in (.01,.03):
                results.append(dict(edge=e,fraction=f,kelly=k,slippage=s,**simulate(rows,e,f,k,s)))
    report=dict(scope='Exploratory hypothetical fills; unknown depth; assumed fee rate 0.07; no independent holdout',matched=len(rows),predictions=len(predictions),results=results)
    with open('value_report.json','w') as f: json.dump(report,f,indent=2)
    print(json.dumps(report))
if __name__=='__main__': main()
