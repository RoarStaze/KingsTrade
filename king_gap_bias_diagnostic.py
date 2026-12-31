"""M162: earlier-only quote-implied gap offset diagnostic, no order policy."""
import argparse,json,math
from pathlib import Path
from collections import defaultdict
import numpy as np
from scipy.special import ndtr,ndtri
from king_monotone_price import load,BLOCKS,sigmoid
from king_reverse_factorization import market_example
from king_debit_cap import FEE,resized
from king_paired_walkforward import ts
from king_quote_calibration import checked
from king_source_direction import scores
from king_coinflip_diagnostic import band,BANDS,paired_bootstrap
PRIOR_SHA='40dcf783672aacc044e4d9895d44fab1308c6d4c5335cc1bdbba7172a38cfec4'
NAMES=('raw_quote','raw_gap','corrected_gap')

def offset(prior,day):
    valid=[r for r in prior if day-7*86400<=r['day']<day]
    days=len({r['day'] for r in valid})
    if len(valid)<192 or days<3:return None,len(valid),days
    val=[r['gap']-float(ndtri(np.clip(r['raw_quote'],1e-6,1-1e-6))) for r in valid]
    if not np.isfinite(val).all():raise ValueError('Invalid bias evidence')
    return float(np.median(val)),len(valid),days

def summarize(rows):
    y=[r['yes'] for r in rows];d=[r['day'] for r in rows]
    return dict(count=len(rows),scores={k:scores(y,[r[k] for r in rows]) for k in NAMES},
                paired={k:paired_bootstrap(y,[r['corrected_gap'] for r in rows],[r[k] for r in rows],d) for k in ('raw_quote','raw_gap')})

def evaluation(rows):
    group=defaultdict(list)
    for r in rows:group[r['day']].append(r)
    hist=[];evaluated=[];coverage={}
    for day,block in sorted(group.items()):
        b,n,d=offset(hist,day);coverage[str(day)]=dict(prior=n,days=d,offset=b,target=len(block))
        if b is not None:
            evaluated.extend(dict(r,raw_gap=float(ndtr(r['gap'])),corrected_gap=float(ndtr(r['gap']-b))) for r in block)
        # Only label-free features enter history; no settlement labels retained.
        hist.extend({k:r[k] for k in ('day','gap','raw_quote')} for r in block)
        hist=[r for r in hist if r['day']>=day-7*86400]
    return evaluated,coverage

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M158 archive coverage mismatch')
    out=dict(scope='Prior-only label-free structural gap location correction diagnosis on reused market history.',prior_sha=PRIOR_SHA,archive_coverage=cov,results={},authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        data=[]
        for r in rows:
            z=resized(r,ev[r['close']],fee);x,y=market_example(z,8)
            if x is None:continue
            p=sigmoid(x[0])
            if z['options'][0]['side']=='no':p=1-(1-p)
            data.append(dict(close=r['close'],day=int(r['at']//86400)*86400,yes=y,raw_quote=p,gap=x[4]))
        pred,coverage=evaluation(data);allrows=[];blocks={}
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);ref=prior['blocks'][tag][fee]
            if 'qualification' in ref:continue
            original=[r for r in data if a<=r['close']<b]
            raw=scores([r['yes'] for r in original],[r['raw_quote'] for r in original])
            if raw!=ref['accuracy']['raw_reverse']:raise ValueError('M158 reference score mismatch')
            matched=[r for r in pred if a<=r['close']<b]
            blocks[tag]=dict(original=len(original),matched=summarize(matched));allrows.extend(matched)
        total=summarize(allrows);a=total['scores']['corrected_gap'];gate=bool(a['count'] and all(a['accuracy']>total['scores'][k]['accuracy'] and all(a[q]<total['scores'][k][q] for q in ('brier','logloss')) for k in ('raw_quote','raw_gap')))
        result=dict(coverage=coverage,overall=total,blocks=blocks,bands={k:summarize([r for r in allrows if band(r['raw_quote'])==k]) for k in BANDS},forecast_gate=gate)
        out['results'][fee]=result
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
