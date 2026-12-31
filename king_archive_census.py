"""M209: audit historical evidence coverage; no fitting, orders or fill claims."""
import argparse
from collections import Counter
from datetime import datetime,timezone
from decimal import Decimal
import json
from pathlib import Path

from king_pooled_joint import SPECS,stamp,make_row
from king_checkpoint_replay import SOURCE_SHA
from king_paired_joint import parse as parse_pair
from king_octnov_usd_forecast import SOURCE_SHA as FUTURES_SHA,load as load_futures
from king_quote_calibration import checked

DAY=86400
STEP=900

def register(by_id,by_close,ticker,close):
    if not isinstance(ticker,str) or not ticker or close in by_close or ticker in by_id:
        raise ValueError('Duplicate or alias in historical source')
    by_id[ticker]=close
    by_close[close]=ticker

def calendar(closes,start,end):
    """UTC grid denominator is theoretical, not a listing-completeness claim."""
    if start%DAY or end%DAY or end<=start or any(t%STEP or not start<=t<end for t in closes):
        raise ValueError('Invalid historical close grid')
    days=Counter(int(t//DAY) for t in closes)
    streak=longest=0
    for day in range(int(start//DAY),int(end//DAY)):
        streak=0 if day in days else streak+1
        longest=max(streak,longest)
    return dict(rounds=len(closes),expected_grid_slots=int((end-start)//STEP),
                days_observed=len(days),days_missing=int((end-start)//DAY)-len(days),
                full_grid_days=sum(n==96 for n in days.values()),
                longest_empty_run_days=longest)

def evidence_counts(ev,options):
    c=Counter(eligible_sides=len(options),sides_with_any_post_print=0,
              sides_with_at_least_point1_at_proxy=0,
              sides_with_at_least_one_at_proxy=0,sides_with_at_least_ten_at_proxy=0)
    for o in options:
        levels=ev['post'][o['side']]
        c['sides_with_any_post_print']+=bool(levels)
        qty=sum((Decimal(q) for p,q in levels if Decimal(p)<=Decimal(str(o['price']))),Decimal(0))
        for q,k in (('0.1','point1'),('1','one'),('10','ten')):
            c[f'sides_with_at_least_{k}_at_proxy']+=qty>=Decimal(q)
    return dict(c)

def count_row(totals,ev,options):
    totals.update(evidence_counts(ev,options))
    totals['markets']+=1
    totals['both_sides']+=len(options)==2
    totals['one_side']+=len(options)==1
    totals['no_side']+=not options

def run(root,futures):
    root=Path(root);futures=Path(futures)
    ids={};closes={};archives={};early=Counter();late=Counter();paired=0
    for name,sha,lo,hi,count,_ in SPECS:
        path=root/('KalshiEdge_BTC_'+name+'.json' if name.startswith('Horizons') else 'KalshiEdge_BTC480_'+name+'.json')
        d=checked(path,sha)
        raw=[v for day in d['days'].values() for v in day['data']] if 'days' in d else d['data']
        if len(raw)!=count:raise ValueError('Unexpected signed archive count')
        rows=Counter();times=set()
        for item in raw:
            pair=None
            if isinstance(item,list):
                if sha!=SOURCE_SHA or d['policy']!='BTC_MATCHED_480_240_JULY_V1':
                    raise ValueError('Unexpected paired source')
                pair=item; ticker,_,p=parse_pair(pair)
                paired+=bool(p[0]['options'] and p[1]['options'])
                count_row(late,pair[1]['evidence'],p[1]['options'])
                item=pair[0]
            r=item['row'];ev=item['evidence'] if 'evidence' in item else d['evidence'][r['ticker']]
            x=make_row(item,ev,stamp(lo),stamp(hi))
            if pair is not None and (ticker!=r['ticker'] or p[0]['close']!=x['close'] or p[0]['options']!=x['options']):
                raise ValueError('Early paired identity mismatch')
            register(ids,closes,r['ticker'],x['close']);times.add(x['close'])
            count_row(rows,ev,x['options'])
        archives[name]=dict(sha256=sha,coverage=calendar(times,stamp(lo).timestamp(),stamp(hi).timestamp()),prints=dict(rows))
        early.update(rows)
    # Existing loader verifies hash, policy, calendar, clocks and feature lineage.
    frows=load_futures(futures); fraw=checked(futures,FUTURES_SHA)['data']
    from king_octnov_usd_forecast import parse
    fids={};fcloses={}
    for item in fraw:
        x=parse(item);register(fids,fcloses,item['row']['ticker'],x['close'])
    if set(fcloses)!={r['close'] for r in frows}:raise ValueError('Futures clock mismatch')
    overlap=set(ids)&set(fids)
    if any(ids[k]!=fids[k] for k in overlap):raise ValueError('Cross-source ticker alias')
    overlap_closes=set(closes)&set(fcloses)
    if any(closes[k]!=fcloses[k] for k in overlap_closes):raise ValueError('Cross-source close alias')
    if len(overlap)!=len(overlap_closes):raise ValueError('Cross-source identity mismatch')
    start=stamp('2026-02-01').timestamp();end=stamp('2026-12-03').timestamp()
    return dict(scope='Previously examined normalized archive census only; theoretical UTC grid slots are not proof of listing or missing-data cause.',
        sources=archives,early_480_print_proxy=dict(early),late_240_print_proxy=dict(late),
        both_checkpoints_with_options=paired,
        forecast_only_futures=dict(sha256=FUTURES_SHA,markets=len(fids),overlap_markets=len(overlap),
                                   unique_additional_markets=len(fids)-len(overlap)),
        calendar_480_print=calendar(set(closes),start,end),
        calendar_forecast_union=calendar(set(closes)|set(fcloses),start,end),
        unique_markets=len(set(ids)|set(fids)),actual_account_fills_available=False,
        executable_book_and_receipt_available=False,
        print_proxy_note='Post-print price-binned quantities are not executable depth, queue position, causal fill timestamps or actual orders; no P&L is estimated.',
        authorizes_orders=False,authorizes_promotion=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',type=Path,required=True)
    p.add_argument('--futures',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    with out.open('x') as f:
        json.dump(run(a.archive_root,a.futures),f,indent=2,allow_nan=False)
if __name__=='__main__':main()
