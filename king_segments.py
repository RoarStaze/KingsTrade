"""Independent calibration of conditional value segments; no live orders."""
from collections import defaultdict
from structural import paired_ci

def segment(trade):
    p=trade['price']; e=trade['edge']
    price_band=0 if p<.35 else 1 if p<.65 else 2
    edge_band=0 if e<.05 else 1 if e<.10 else 2
    return (price_band,edge_band)

def learn_segments(rows,ps,margin):
    from king_value import entry
    if len(rows)!=len(ps): raise ValueError('Prediction mismatch')
    groups=defaultdict(dict)
    for r,p in sorted(zip(rows,ps),key=lambda v:(v[0]['observed'],v[0]['ticker'])):
        t=entry(r,p,0.,2000.,.03,margin)
        if t is None: continue
        k=segment(t)
        if r['ticker'] in groups[k]: continue
        won=int(bool(r['outcome'])==(t['side']=='yes'))
        groups[k][r['ticker']]=(r['observed'],won-t['cost']/t['quantity'])
    eligible={}
    for k,group in groups.items():
        if len(group)<60: continue
        pairs=list(group.values())
        ci=paired_ci([dict(observed=t) for t,_ in pairs],[v for _,v in pairs])
        if ci['days']<7 or ci['low']<=0: continue
        eligible[k]=dict(markets=len(group),days=ci['days'],mean_net_per_contract=ci['mean'],lower=ci['low'],upper=ci['high'])
    return eligible

def permits(segments,trade):
    return segment(trade) in segments
