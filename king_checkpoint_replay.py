"""M54: offline two-checkpoint historical diagnostics; never submits orders.

The normalized archive is private, previously examined evidence. No fit or
production trade policy is changed. Last trade prices and subsequent prints
are proxies, not executable asks, depth or realized fills.
"""
import argparse
import hashlib
import json
import math
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from paper import candidate

SOURCE_SHA='da042fe37c87478c21a41b1da56b436c429fc7bd3996d35679f875f76fc75fc7'
HORIZONS=(480,240)
MODELS=('fresh_trade_vwap','market_affine','ridge_interaction','structural_fit')
MODES={'480':(0,), '240':(1,), 'first':(0,1)}


def validate_evidence(ev):
    if not isinstance(ev,dict) or set(ev)!={'last','post'} or not isinstance(ev['last'],dict) or not isinstance(ev['post'],dict) or set(ev['post'])!={'yes','no'} or not set(ev['last'])<={'yes','no'}:
        raise ValueError('Missing or malformed print evidence')
    for p in ev['last'].values():
        if not 0<Decimal(p)<1: raise ValueError('Invalid last price')
    for side,levels in ev['post'].items():
        if not isinstance(levels,list): raise ValueError('Missing post print evidence')
        last=Decimal(0)
        for p,q in levels:
            p,q=Decimal(p),Decimal(q)
            if not p.is_finite() or not q.is_finite() or not last<p<1 or q<=0: raise ValueError('Invalid print level')
            last=p


def replay(pairs,probs,indices):
    """Compare fixed historical paper rules, one proposal per market, no retry.

    The ten-contract depth argument is an explicit assumption, screened by
    subsequent historical same-side public trade volume. No actual fills.
    The time of receipt conservatively releases the simulated bankroll.
    """
    if indices not in MODES.values() or set(probs)!={'480','240'} or any(len(v)!=len(pairs) for v in probs.values()):
        raise ValueError('Unmatched checkpoint inputs')
    return _replay(pairs,probs,indices,HORIZONS)


def replay_single(rows,probs):
    """Single 480-second archive, using exactly the M54 paper arithmetic."""
    if len(rows)!=len(probs): raise ValueError('Unmatched 480-second inputs')
    return _replay([(r,) for r in rows],{'480':probs},(0,),(480,))


def _replay(pairs,probs,indices,horizons):
    bankroll=peak=2000.; dd=0.; intents=supported=wins=0
    expected=fees=spent=0.; daily=defaultdict(float); by_horizon=defaultdict(int)
    available=None; seen=set(); previous=None
    for j,pair in enumerate(pairs):
        if len(pair)!=len(horizons): raise ValueError('Missing checkpoint')
        rows=[p[0] for p in pair]; a=rows[0]
        if any(x.ticker!=a.ticker or x.close!=a.close or x.receipt!=a.receipt or x.y!=a.y for x in rows) or a.ticker in seen or a.y not in (0,1) or not a.close<a.receipt or any(x.checkpoint>=x.close for x in rows) or any(x.checkpoint>=y.checkpoint for x,y in zip(rows,rows[1:])) or (previous is not None and a.close<=previous):
            raise ValueError('Inconsistent or duplicate market')
        if any((x.close-x.checkpoint).total_seconds()!=h for x,h in zip(rows,horizons)):
            raise ValueError('Incorrect horizon')
        seen.add(a.ticker); previous=a.close
        for item in pair: validate_evidence(item[4])
        for i in indices:
            row,_,_,_,ev=pair[i]; horizon=str(horizons[i]); prob=float(probs[horizon][j])
            if not math.isfinite(prob) or not 0<=prob<=1: raise ValueError('Invalid forecast')
            if available is not None and row.checkpoint<=available: continue
            quotes={side:(float(ev['last'][side]),10) if side in ev['last'] else (1.,0) for side in ('yes','no')}
            t=candidate(prob,quotes,bankroll)
            if t is None: continue
            intents+=1; by_horizon[horizon]+=1
            volume=sum((Decimal(q) for p,q in ev['post'][t['side']] if Decimal(p)<=Decimal(str(t['price']))),Decimal(0))
            if volume>=t['quantity']:
                supported+=1; won=(t['side']=='yes')==bool(row.y); wins+=int(won)
                profit=t['quantity']*int(won)-t['cost']; expected+=t['quantity']*t['edge']; fees+=t['fee']; spent+=t['cost']
                bankroll+=profit; peak=max(peak,bankroll); dd=max(dd,peak-bankroll); daily[row.close.date().isoformat()]+=profit; available=row.receipt
            break
    return dict(markets=len(pairs),intents=intents,supported=supported,wins=wins,pnl=round(bankroll-2000,4),expected=round(expected,4),fees=round(fees,4),spent=round(spent,4),drawdown=round(dd,4),positive_days=sum(p>0 for p in daily.values()),days=dict(daily),intents_by_horizon=dict(by_horizon))


def run(source):
    # KalshiEdge's pinned historical research module is used only offline.
    from kalshi_edge.bootstrap import public_btc_horizons as h
    source=Path(source)
    with source.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=SOURCE_SHA: raise ValueError('Archive digest mismatch')
    bundle=json.loads(source.read_text());
    if bundle['policy']!=h.POLICY: raise ValueError('Unexpected archive policy')
    pairs=[]
    for _,record in sorted(bundle['days'].items()):
        for pair in record['data']:
            a,b=map(h.decode_row,pair); h.validate_pair(a[0],b[0]); pairs.append((a,b))
    pairs.sort(key=lambda p:p[0][0].close)
    if len(pairs)!=1892 or len({p[0][0].ticker for p in pairs})!=len(pairs): raise ValueError('Unexpected pair count')
    dev=[p for p in pairs if p[0][0].close<h.TEST]; held=[p for p in pairs if p[0][0].close>=h.TEST]
    models,extras,sizes,_,choices=h.fit(dev)
    if sizes!={'train':940,'calibration':190,'gate':190} or h.canonical(choices)!=h.canonical(bundle['gate']['choices']): raise ValueError('Original #511 fit/gate mismatch')
    gate=[p for p in dev if h.GATE<=p[0][0].close<h.TEST and p[0][0].receipt<h.TEST-h.m.EMBARGO]
    if len(held)!=566: raise ValueError('Unexpected observed test count')
    def compute(part):
        probabilities={}
        for i,n in enumerate(HORIZONS):
            key=str(n); group=[p[i] for p in part]; x,extra=extras[key]; x.update({a[0].ticker:extra(a) for a in group}); probabilities[key]=models[key]([a[0] for a in group])
        return {model:{mode:replay(part,{n:ps[model] for n,ps in probabilities.items()},indices) for mode,indices in MODES.items()} for model in MODELS}
    return dict(scope='Exploratory reused July 1–20 two-checkpoint research; original King paper candidate sizing/5pp margin; last print price proxy and following same-side quantity evidence; no actual fills, no live orders, no new independent holdout.',source_sha=SOURCE_SHA,original_gate_reproduced=True,sizes=sizes,gate=compute(gate),previously_observed_test=compute(held),no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--archive',required=True,type=Path); parser.add_argument('--output',required=True,type=Path); args=parser.parse_args()
    out=args.output.resolve(); repo=Path(__file__).resolve().parent
    if out.is_relative_to(repo) or out.exists(): raise ValueError('Use a new private external output path')
    result=run(args.archive)
    with out.open('x') as f: json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=='__main__': main()
