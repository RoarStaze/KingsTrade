"""M58: diagnostic repricing and settlement attribution, never an entry or exit rule."""
import argparse
import hashlib
import json
import math
from datetime import datetime,timezone
from pathlib import Path
from statistics import mean
from king_value import quote_at
from synchronized import midpoint
from paper import fee
from structural import paired_ci

CEILING=datetime(2026,12,3,tzinfo=timezone.utc).timestamp()
PARTS=('fit','calibration','validation','test','extension')

def checked(path,sha):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha: raise ValueError('Archive digest mismatch')
    return json.loads(raw)

def close_enough(a,b):
    return math.isfinite(a) and math.isfinite(b) and abs(a-b)<1e-8

def summarize(v):
    if not v: return dict(n=0)
    def ci(values):
        days=len({int(r['observed']//86400) for r in v})
        if days<5:
            return dict(mean=mean(values),low=None,high=None,days=days,method='Descriptive only; fewer than five UTC days')
        return paired_ci(v,values)
    return dict(n=len(v),avg_prior=mean(x['prior'] for x in v),avg_now=mean(x['now'] for x in v),
        avg_next=mean(x['nxt'] for x in v),avg_forecast=mean(x['p'] for x in v),settlement_win=mean(x['y'] for x in v),
        forecast_overstatement=ci([x['p']-x['y'] for x in v]),
        market_residual=ci([x['y']-x['now'] for x in v]),
        prior_to_now=ci([x['now']-x['prior'] for x in v]),next_markout=ci([x['nxt']-x['now'] for x in v]),
        next_vs_claim=ci([x['p']-x['nxt'] for x in v]),
        raw_vs_market_brier=ci([(x['p']-x['y'])**2-(x['now']-x['y'])**2 for x in v]),
        gross_settlement=mean(x['y']-x['ask'] for x in v),
        net_settlement=mean(x['y']-x['cost'] for x in v),
        markout_positive=sum(x['nxt']-x['now']>1e-9 for x in v),
        markout_negative=sum(x['now']-x['nxt']>1e-9 for x in v),
        avg_spread=mean(2*(x['ask']-x['now']) for x in v))

def audit(rows,quotes,original):
    idx={r['ticker']:r for r in rows}
    if not idx or len(idx)!=len(rows) or set(idx)!=set(quotes):
        raise ValueError('Unexpected market universe')
    # Check all archive timing before scoring any outcome.
    for r in rows:
        if not (math.isfinite(r['observed']) and math.isfinite(r['settled']) and
                r['observed']+480<=r['settled']<CEILING):
            raise ValueError('Protected or invalid market timestamp')
    seen=set(); result={}; cohort=original['diagnostic']
    if not cohort or set(cohort)-set(PARTS): raise ValueError('Unexpected original cohort')
    last_close=-math.inf
    for part in PARTS:
        if part not in cohort: continue
        records=cohort[part]['0.03']['records'];vals=[];missing=0;closes=[]
        for e in records:
            r=idx.get(e['ticker']);t=e['observed'];h=e['horizon']
            if (r is None or e['ticker'] in seen or not math.isfinite(t) or h not in (2,3)
                or t+60*h!=r['observed']+480 or e['side'] not in ('yes','no')):
                raise ValueError('Foreign, duplicate or misaligned original opportunity')
            seen.add(e['ticker']);closes.append(t+60*h)
            if r['outcome'] not in (0,1) or e['won']!=int(bool(r['outcome'])==(e['side']=='yes')):
                raise ValueError('Settlement identity mismatch')
            q=[quote_at(quotes[e['ticker']],t+offset) for offset in (-60,0,60)]
            probs=[(midpoint(a) if e['side']=='yes' else 1-midpoint(a)) if a else None for a in q]
            p=e['probability'];y=e['won'];ask=e['ask'];price=round(ask+.03,4)
            if not (0<=p<=1 and q[1] is not None and close_enough(probs[1],e['market'])
                    and close_enough(q[1][e['side']],ask) and 0<price<1
                    and close_enough(price,e['price'])
                    and close_enough(price+fee(10,price)/10,e['cost'])
                    and close_enough(y-e['cost'],e['net']) and close_enough(p-e['cost'],e['expected'])):
                raise ValueError('Original quote or accounting mismatch')
            if probs[0] is None or probs[2] is None:
                missing+=1;continue
            prior,now,nxt=probs
            vals.append(dict(observed=t,h=h,prior=prior,now=now,nxt=nxt,p=p,y=y,ask=ask,cost=e['cost']))
        if closes:
            if min(closes)<=last_close: raise ValueError('Overlapping or unordered partitions')
            last_close=max(closes)
        result[part]=dict(original=len(records),missing=missing,matched=summarize(vals),
            by_horizon={str(h):summarize([x for x in vals if x['h']==h]) for h in (2,3)})
    return dict(scope='Reused historical first-trigger cohort; indicative midpoint repricing, not executable sale or fill. No model, policy, new holdout or trade selection.',
                parts=result,no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('rows','quotes','original'):
        p.add_argument('--'+name,required=True,type=Path)
        p.add_argument('--'+name+'-sha256',required=True)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():
        raise ValueError('Use a new private output path outside the checkout')
    # Only locally provided, authorized archive inputs; no network or account path.
    r=audit(checked(a.rows,a.rows_sha256),checked(a.quotes,a.quotes_sha256),checked(a.original,a.original_sha256))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
