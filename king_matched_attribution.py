"""M59: fixed matched-price observational control, no trading or policy selection."""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean
from king_signal_attribution import CEILING,PARTS,checked,audit
from king_value import quote_at
from synchronized import midpoint
from structural import paired_ci
from paper import fee

TOLERANCES=(.05,.05,.02)
COVARIATES=('m','change','spread')

def pre_quote(r,quotes,h,side):
    t=r['observed']+480-h*60
    prior,current=[quote_at(quotes[r['ticker']],t+d) for d in (-60,0)]
    if prior is None or current is None:return None
    def mid(q):return midpoint(q) if side=='yes' else 1-midpoint(q)
    m=mid(current);ask=current[side];price=round(ask+.03,4)
    if not 0<price<1:return None
    return dict(ticker=r['ticker'],observed=t,h=h,side=side,m=m,change=m-mid(prior),
                spread=2*(ask-m),cost=price+fee(10,price)/10)

def match_pairs(rows,quotes,original):
    """Freeze all pairs using only time, side, and prior/current quotes."""
    idx={r['ticker']:r for r in rows}
    if not idx or len(idx)!=len(rows) or set(idx)!=set(quotes):raise ValueError('Unexpected market universe')
    if any(not (math.isfinite(r['observed']) and math.isfinite(r['settled']) and r['observed']+480<=r['settled']<CEILING) for r in rows):
        raise ValueError('Protected or invalid market timestamp')
    cohort=original['diagnostic'];selected=set();parts={}
    if not cohort or set(cohort)-set(PARTS):raise ValueError('Unexpected original cohort')
    last=-math.inf
    for part in PARTS:
        if part not in cohort:continue
        rs=cohort[part]['0.03']['records'];closes=[]
        for e in rs:
            r=idx.get(e['ticker']);h=e['horizon'];t=e['observed']
            if (r is None or e['ticker'] in selected or h not in (2,3) or not math.isfinite(t)
                or e['side'] not in ('yes','no') or t+60*h!=r['observed']+480):
                raise ValueError('Invalid selected market')
            selected.add(e['ticker']);closes.append(t+60*h)
        if closes:
            if min(closes)<=last:raise ValueError('Overlapping partitions')
            last=max(closes)
        parts[part]=rs
    controls=defaultdict(list)
    for r in rows:
        if r['ticker'] in selected:continue
        for h in (2,3):
            for side in ('yes','no'):
                c=pre_quote(r,quotes,h,side)
                if c:controls[int(c['observed']//86400),h,side].append(c)
    used=set();result={}
    for part,rs in parts.items():
        pairs=[];result[part]=pairs
        if not rs:continue
        lo=min(e['observed']+60*e['horizon'] for e in rs);hi=max(e['observed']+60*e['horizon'] for e in rs)
        for e in sorted(rs,key=lambda x:(x['observed'],x['ticker'])):
            x=pre_quote(idx[e['ticker']],quotes,e['horizon'],e['side'])
            if not x:continue
            candidates=[]
            for c in controls[int(x['observed']//86400),x['h'],x['side']]:
                if c['ticker'] in used or not lo<=c['observed']+60*c['h']<=hi:continue
                ds=tuple(abs(x[k]-c[k]) for k in COVARIATES)
                if all(d<=t+1e-9 for d,t in zip(ds,TOLERANCES)):
                    candidates.append((sum((d/t)**2 for d,t in zip(ds,TOLERANCES)),
                                       abs(x['observed']-c['observed']),c['ticker'],c))
            if candidates:
                c=min(candidates,key=lambda a:a[:3])[-1]
                used.add(c['ticker']);pairs.append((x,c))
    return result

def analyze(rows,quotes,original):
    pairs=match_pairs(rows,quotes,original)
    # Validate original outcomes and fee arithmetic only after the pairs are frozen.
    audit(rows,quotes,original)
    idx={r['ticker']:r for r in rows};result={}
    def finish(r):
        y=idx[r['ticker']]['outcome']
        if y not in (0,1):raise ValueError('Invalid control outcome')
        quote=quote_at(quotes[r['ticker']],r['observed']+60)
        nxt=None if quote is None else (midpoint(quote) if r['side']=='yes' else 1-midpoint(quote))
        return dict(r,payout=int(bool(y)==(r['side']=='yes')),next=nxt)
    def avg(fn,pp):return mean(fn(a,b) for a,b in pp) if pp else None
    def difference(fn,pp):
        if not pp:return None
        a=[x for x,c in pp];d=[fn(x)-fn(c) for x,c in pp]
        days=len({int(x['observed']//86400) for x in a})
        return paired_ci(a,d) if days>=5 else dict(mean=mean(d),low=None,high=None,days=days)
    for part,pp in pairs.items():
        pp=[(finish(x),finish(c)) for x,c in pp]
        marks=[(x,c) for x,c in pp if x['next'] is not None and c['next'] is not None]
        output=dict(original=len(original['diagnostic'][part]['0.03']['records']),matched=len(pp),known_markout=len(marks),
            distance={f:avg(lambda x,c:abs(x[f]-c[f]),pp) for f in COVARIATES})
        for f,fn,group in (('midpoint',lambda x:x['m'],pp),('prior_change',lambda x:x['change'],pp),
                ('net_settlement',lambda x:x['payout']-x['cost'],pp),
                ('settlement_residual',lambda x:x['payout']-x['m'],pp),
                ('next_markout',lambda x:x['next']-x['m'],marks)):
            output[f]=dict(selected=avg(lambda a,b:fn(a),group),control=avg(lambda a,b:fn(b),group),
                           paired_difference=difference(fn,group))
        result[part]=output
    return dict(scope='Reused historical observational matched-price controls; no causal effect, new holdout, fills, model fit or trading policy. Midpoint markouts are indicative only.',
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
    r=analyze(checked(a.rows,a.rows_sha256),checked(a.quotes,a.quotes_sha256),checked(a.original,a.original_sha256))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
