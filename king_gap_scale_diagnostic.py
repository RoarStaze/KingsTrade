"""M164: earlier-only robust quote-implied gap location and scale diagnostic."""
import argparse,json,math
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.special import ndtr,ndtri
from king_monotone_price import load,BLOCKS,sigmoid
from king_reverse_factorization import market_example
from king_debit_cap import FEE,resized
from king_paired_walkforward import ts
from king_quote_calibration import checked
from king_gap_bias_diagnostic import offset,evaluation,summarize as old_summary
from king_source_direction import scores
from king_coinflip_diagnostic import band,BANDS,paired_bootstrap
PRIOR_SHA='fb70b9327ee1efd953f4f394b8d3ced14babdc4c3f582446f449ec7e02b1e5a2'
NAMES=('raw_quote','raw_gap','corrected_gap','affine_gap')

def transform(prior,day):
    b,n,d=offset(prior,day)
    if b is None:return None,n,d
    valid=[r for r in prior if day-7*86400<=r['day']<day]
    gap=np.array([r['gap'] for r in valid]);mid=ndtri(np.clip([r['raw_quote'] for r in valid],1e-6,1-1e-6))
    gm,zm=float(np.median(gap)),float(np.median(mid));ga,za=float(np.median(np.abs(gap-gm))),float(np.median(np.abs(mid-zm)))
    if not np.isfinite([gm,zm,ga,za]).all() or ga<=0 or za<=0:return None,n,d
    return (gm,zm,za/ga),n,d

def evaluate(rows):
    group=defaultdict(list)
    for r in rows:group[r['day']].append(r)
    hist=[];out=[];cov={}
    for day,block in sorted(group.items()):
        b,_,_=offset(hist,day);m,n,d=transform(hist,day)
        cov[str(day)]=dict(prior=n,days=d,parameters=list(m) if m is not None else None,target=len(block))
        if m is not None:
            gm,zm,ratio=m
            out.extend(dict(r,raw_gap=float(ndtr(r['gap'])),corrected_gap=float(ndtr(r['gap']-b)),affine_gap=float(ndtr(zm+ratio*(r['gap']-gm)))) for r in block)
        hist.extend({k:r[k] for k in ('day','gap','raw_quote')} for r in block)
        hist=[r for r in hist if r['day']>=day-7*86400]
    return out,cov

def describe(rows):
    y=[r['yes'] for r in rows];d=[r['day'] for r in rows]
    return dict(count=len(rows),scores={k:scores(y,[r[k] for r in rows]) for k in NAMES},
                paired={k:paired_bootstrap(y,[r['affine_gap'] for r in rows],[r[k] for r in rows],d) for k in NAMES if k!='affine_gap'})

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M162 archive coverage mismatch')
    out=dict(scope='Historical prior-only label-free robust affine structural gap correction; no orders or promotion.',prior_sha=PRIOR_SHA,archive_coverage=cov,results={},authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        data=[]
        for r in rows:
            z=resized(r,ev[r['close']],fee);x,y=market_example(z,8)
            if x is None:continue
            p=sigmoid(x[0])
            if z['options'][0]['side']=='no':p=1-(1-p)
            data.append(dict(close=r['close'],day=int(r['at']//86400)*86400,yes=y,raw_quote=p,gap=x[4]))
        old,cov0=evaluation(data);ref=prior['results'][fee]
        if cov0!=ref['coverage']:raise ValueError('M162 signed earlier offset coverage mismatch')
        new,cov=evaluate(data);allrows=[];allold=[];blocks={}
        for tag,lo,hi in BLOCKS:
            if tag not in ref['blocks']:continue
            a,b=ts(lo),ts(hi);o=[r for r in old if a<=r['close']<b];n=[r for r in new if a<=r['close']<b]
            if old_summary(o)!=ref['blocks'][tag]['matched']:raise ValueError('M162 control mismatch')
            ids={r['close'] for r in n};aligned=[r for r in o if r['close'] in ids]
            if old_summary(aligned)!=old_summary(n):raise ValueError('M162 matched control mismatch')
            blocks[tag]=dict(original=len(o),matched=describe(n));allrows.extend(n);allold.extend(o)
        if old_summary(allold)!=ref['overall']:raise ValueError('M162 overall control mismatch')
        total=describe(allrows);a=total['scores']['affine_gap'];gate=bool(a['count'] and all(a['accuracy']>total['scores'][k]['accuracy'] and all(a[q]<total['scores'][k][q] for q in ('brier','logloss')) for k in ('raw_quote','corrected_gap')))
        out['results'][fee]=dict(original=len(allold),overall=total,coverage=cov,blocks=blocks,bands={k:describe([r for r in allrows if band(r['raw_quote'])==k]) for k in BANDS},forecast_gate=gate)
        print(fee,total,'gate',gate,flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
