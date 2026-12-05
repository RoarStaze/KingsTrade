"""M51: matched historical entry-route evidence, never verified fills."""
import gzip
import json
import math
from pathlib import Path
from statistics import mean
from collections import defaultdict
from paper import fee
from king_passive import quote_support
from structural import paired_ci

PARTS=('fit','calibration','validation','test','extension')
COUNTS=(336,137,112,81,5)
RESERVES=(0.,.01,.03,.05)
N=10
ROUTES=('immediate_quote','immediate_print','immediate_print_volume',
        'passive_quote_through','passive_quote_worst','passive_print_at',
        'passive_print_through','passive_print_volume','passive_both')

def entry_prices(e):
    a,p=e['ask'],e['market']
    other=a+1-2*p
    bid=round(1-other,8)
    if not all(math.isfinite(x) for x in (a,p,bid)) or not 0<a<1 or not 0<p<1 or not 0<bid<=a+1e-8 or not 0<other<1:
        raise ValueError('Invalid archived quote')
    limit=math.floor((min(bid,a-.01)+1e-9)*100)/100
    return a,limit if limit>0 else None

def print_evidence(e,trades,limit,immediate):
    if trades is None: return None
    if not isinstance(trades,list): raise ValueError('Invalid trade archive')
    t=e['observed']; side=e['side']; seen=set()
    if side not in ('yes','no'): raise ValueError('Invalid proposal side')
    at=through=buy=0.
    count=0
    for r in trades:
        tm,p,q=r['t'],r['p'],r['qty']
        if not all(math.isfinite(x) for x in (tm,p,q)) or not 0<=p<=1 or q<=0 or r['side'] not in ('yes','no') or not r['id'] or r['id'] in seen:
            raise ValueError('Invalid or duplicate trade')
        seen.add(r['id'])
        # Strictly after the decision; no prints from the decision second or next minute boundary.
        if not t+1<=tm<t+60: continue
        count+=1
        price=p if side=='yes' else 1-p
        if r['side']==side and immediate is not None and price<=immediate+1e-9:
            buy+=q
        if r['side']!=side and limit is not None:
            if price<=limit+1e-9: at+=q
            if price<limit-1e-9: through+=q
    return dict(passive_at_or_better_volume=at,passive_through_volume=through,
                immediate_buy_volume=buy,window_prints=count)

def audit_event(e,quote,trades,reserve):
    if reserve not in RESERVES: raise ValueError('Unexpected reserve')
    if e['side'] not in ('yes','no') or e['won'] not in (0,1) or not 0<=e['probability']<=1:
        raise ValueError('Invalid frozen opportunity')
    ask,limit=entry_prices(e)
    def cost(price):
        if price is None or not 0<price+reserve<1: return None
        p=round(price+reserve,4)
        return (N*p+fee(N,p))/N
    immediate=cost(ask); passive=cost(limit)
    # Reserve changes simulated cost, never the posted passive limit.
    data=print_evidence(e,trades,limit,ask+reserve if immediate is not None else None)
    q=quote.get(e['side']) if quote is not None else None
    through=None if q is None or passive is None else q['low']<limit-1e-9
    worst=None if q is None or passive is None else q['high']<limit-1e-9
    def check(k,minimum=0):
        return None if data is None else data[k]>=minimum if minimum else data[k]>0
    at=check('passive_at_or_better_volume') if passive is not None else None
    pt=check('passive_through_volume') if passive is not None else None
    return dict(e,immediate_cost=immediate,passive_cost=passive,passive_limit=limit,
                immediate_quote=True if immediate is not None else None,
                immediate_print=check('immediate_buy_volume') if immediate is not None else None,
                immediate_print_volume=check('immediate_buy_volume',N) if immediate is not None else None,
                passive_quote_through=through,passive_quote_worst=worst,
                passive_print_at=at,passive_print_through=pt,
                passive_print_volume=check('passive_through_volume',N) if passive is not None else None,
                passive_both=None if through is None or pt is None else through and pt,
                print_window_known=data is not None,quote_window_known=q is not None,prints=data)

def route_report(events,route):
    if route not in ROUTES: raise ValueError('Unknown evidence route')
    known=[e for e in events if e[route] is not None]
    yes=[e for e in known if e[route]]; no=[e for e in known if not e[route]]
    key='immediate_cost' if route.startswith('immediate') else 'passive_cost'
    values=[e['won']-e[key] if e[route] else 0. for e in known]
    pnl=N*sum(values); cost=N*sum(e[key] for e in yes)
    def avg(xs,k): return mean(e[k] for e in xs) if xs else None
    wy=avg(yes,'won'); wn=avg(no,'won')
    return dict(proposals=len(events),known=len(known),missing=len(events)-len(known),
                supported=len(yes),unsupported=len(no),pnl=pnl,cost=cost,
                roi=pnl/cost if cost else None,
                mean_net_per_known_proposal=mean(values) if values else None,
                interval=paired_ci(known,values) if known else None,
                win_rate_supported=wy,win_rate_unsupported=wn,
                win_rate_difference=wy-wn if wy is not None and wn is not None else None,
                predicted_supported=avg(yes,'probability'),
                expected_net_on_supported=mean(e['probability']-e[key] for e in yes) if yes else None,
                actual_net_on_supported=mean(e['won']-e[key] for e in yes) if yes else None)

def evaluate(prior,quotes,windows,m50):
    # M34's original first-trigger cohort; M50 is a distinct benchmark, never a paired comparison.
    keys={}; parts={}
    for part,count in zip(PARTS,COUNTS):
        rs=prior['diagnostic'][part]['0.03']['records']
        if len(rs)!=count: raise ValueError('Unexpected M34 cohort size '+part)
        parts[part]=rs
        for e in rs:
            k=(part,e['ticker'],e['observed'])
            if k in keys or any(e['ticker']==v['ticker'] for v in keys.values()): raise ValueError('Duplicate frozen market')
            keys[k]=e
    archive={}
    for w in windows:
        k=(w['part'],w['ticker'],w['observed'])
        if k not in keys or k in archive: raise ValueError('Foreign or duplicate archived window')
        e=keys[k]
        q=quote_support(quotes.get(e['ticker'],[]),e['observed'])
        archive[k]={reserve:audit_event(e,q,w['trades'],reserve) for reserve in RESERVES}
    results={}
    for part,rs in parts.items():
        cohorts={}
        for reserve in RESERVES:
            events=[]
            for e in rs:
                k=(part,e['ticker'],e['observed'])
                if k in archive: events.append(archive[k][reserve])
                else: events.append(audit_event(e,quote_support(quotes.get(e['ticker'],[]),e['observed']),None,reserve))
            # Same eligible proposals for every route: require both windows and valid costs.
            matched=[e for e in events if e['quote_window_known'] and e['print_window_known']
                     and e['immediate_cost'] is not None and e['passive_cost'] is not None]
            full={route:route_report(events,route) for route in ROUTES}
            paired={route:route_report(matched,route) for route in ROUTES}
            # Exact M34 fixed ten-contract cost arithmetic at 3-cent reserve.
            if reserve==.03:
                if any(e['immediate_cost'] is None or abs(e['immediate_cost']-e['cost'])>1e-9 for e in events):
                    raise ValueError('M34 cost reproduction mismatch '+part)
            # Matched route comparison against immediate quote proxy, per proposed contract.
            baseline=[e['won']-e['immediate_cost'] for e in matched]
            delta={}
            for route in ROUTES:
                key='immediate_cost' if route.startswith('immediate') else 'passive_cost'
                diff=[(e['won']-e[key] if e[route] else 0.)-b for e,b in zip(matched,baseline)]
                delta[route]=paired_ci(matched,diff) if matched else None
            cohorts[str(reserve)]=dict(full=full,matched=paired,matched_count=len(matched),
                paired_delta_vs_immediate=delta,no_trade=dict(pnl=0.,cost=0.,supported=0),
                quote_only_through=sum(e['passive_quote_through'] is True and e['passive_print_through'] is False for e in matched),
                print_only_through=sum(e['passive_quote_through'] is False and e['passive_print_through'] is True for e in matched))
        results[part]=dict(markets=len(rs),print_windows=sum((part,e['ticker'],e['observed']) in archive for e in rs),reserves=cohorts)
    return dict(scope='Historical fixed ten-contract diagnostic, no orders, no fill or queue claims',
                cohort='M34 original 3-cent first-trigger records / M36 archived prints',
                expected_windows=len(keys),archived_windows=len(archive),m34_cost_reproduced=True,
                m50_context=dict(selected_policy=m50['selected_policy'],gate_supported=m50['gate_supported'],
                                 policies=m50['policies'],comparison='Different cohort; not paired'),
                selected_policy=None,qualification='NOT_EVALUATED_DIAGNOSTIC_ONLY',
                results=results)

def main():
    prior=json.loads(Path('m34-input/king_late_report.json').read_text())
    quotes=json.loads(Path('horizon-input/horizon_quotes.json').read_text())
    m50=json.loads(Path('m50-input/king_joint_report.json').read_text())
    with gzip.open('m36-input/king_dynamic_windows.jsonl.gz','rt',encoding='utf-8') as f:
        report=evaluate(prior,quotes,(json.loads(line) for line in f),m50)
    Path('king_execution_evidence_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    print('M51_SUMMARY',json.dumps(dict(expected_windows=report['expected_windows'],archived_windows=report['archived_windows'],
        m34_cost_reproduced=report['m34_cost_reproduced'],qualification=report['qualification'],
        m50_context=report['m50_context'],results={p:{s:{k:dict(supported=v['supported'],missing=v['missing'],pnl=v['pnl'],
            win_rate_supported=v['win_rate_supported'],win_rate_unsupported=v['win_rate_unsupported']) for k,v in r['matched'].items()}
            for s,r in part['reserves'].items()} for p,part in report['results'].items()}),allow_nan=False),flush=True)

if __name__=='__main__': main()
