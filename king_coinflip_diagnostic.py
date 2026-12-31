"""M159: fixed market-confidence bands and paired day-clustered forecast scores."""
import argparse,json,math
from pathlib import Path
import numpy as np
from scipy.special import expit
from king_monotone_price import load,BLOCKS,sigmoid
from king_reverse_factorization import market_example,fit_reverse
from king_broad_reverse import price_model
from king_joint_depth import predict_binary
from king_debit_cap import FEE,resized
from king_aug_micro_context import eligible_single
from king_paired_walkforward import ts
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_source_direction import scores
from king_quote_calibration import checked
PRIOR_SHA='40dcf783672aacc044e4d9895d44fab1308c6d4c5335cc1bdbba7172a38cfec4'
NAMES=('raw_reverse','price_reverse','full_reverse','anchor')
BANDS=('near_coinflip','moderate','strong','extreme')

def band(p):
    if not math.isfinite(p) or not 0<=p<=1:raise ValueError('Invalid raw probability')
    d=abs(p-.5)
    return BANDS[0] if d<=.05+1e-12 else BANDS[1] if d<=.15+1e-12 else BANDS[2] if d<=.30+1e-12 else BANDS[3]

def paired_bootstrap(y,p,base,day):
    y,p,base,day=map(np.asarray,(y,p,base,day))
    if not len(y):return dict(accuracy_delta=None,brier_delta=None,accuracy_interval=None,brier_interval=None,days=0)
    def correct(v):return np.where(v==.5,.5,(v>.5)==(y==1)).astype(float)
    da=correct(p)-correct(base);db=(p-y)**2-(base-y)**2
    days,group=np.unique(day,return_inverse=True);n=len(days)
    out=dict(accuracy_delta=float(da.mean()),brier_delta=float(db.mean()),days=n,accuracy_interval=None,brier_interval=None)
    if n<7:return out
    counts=np.bincount(group);a=np.bincount(group,weights=da);b=np.bincount(group,weights=db)
    rng=np.random.default_rng(159);ix=rng.integers(0,n,size=(2000,n))
    denom=counts[ix].sum(1)
    out.update(accuracy_interval=np.quantile(a[ix].sum(1)/denom,[.025,.975]).tolist(),brier_interval=np.quantile(b[ix].sum(1)/denom,[.025,.975]).tolist())
    return out

def describe(rows):
    y=[r['yes'] for r in rows];day=[r['close']//86400 for r in rows];base=[r['raw_reverse'] for r in rows]
    return dict(count=len(rows),days=len(set(day)),scores={k:scores(y,[r[k] for r in rows]) for k in NAMES},
                paired={k:paired_bootstrap(y,[r[k] for r in rows],base,day) for k in NAMES if k!='raw_reverse'})

def exact_score(actual,ref):
    if set(actual)!=set(ref):raise ValueError('Forecast keys mismatch')
    for k in actual:
        for name,v in actual[k].items():
            q=ref[k][name]
            if (v is None)!=(q is None) or (v is not None and not math.isclose(v,q,rel_tol=1e-12,abs_tol=1e-12)):
                raise ValueError('M158 score mismatch '+k+'/'+name)

def run(root,prior,sha):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M158 archive coverage mismatch')
    out=dict(scope='Market confidence band forecast diagnosis only, reused historical settlement outcomes.',prior_sha=sha,fees={},authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        data=[resized(r,ev[r['close']],fee) for r in rows];allrows=[];blocks={}
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[r for r in data if r['options'] and eligible_single(r,a)];ta=[r for r in data if a<=r['close']<b]
            ref=prior['blocks'][tag][fee]
            if (len(tr),len(ta))!=(ref['train'],ref['target']):raise ValueError('M158 cohort mismatch')
            if 'qualification' in ref:continue
            m=fit_reverse(tr,8);price=price_model(tr);xs,ys=zip(*(market_example(r,8) for r in tr));anchor=fit_anchor(xs,ys)
            if m is None or price is None or anchor is None:raise ValueError('M158 earlier models unavailable')
            _,u,_,_=m;pred=[]
            for r in ta:
                x,y=market_example(r,8)
                if x is None:continue
                pred.append(dict(close=r['close'],yes=y,raw_reverse=sigmoid(x[0]),price_reverse=predict_binary(price,x[:1]),full_reverse=predict_binary(u,x),anchor=anchor_predict(x,anchor)))
            report=describe(pred);exact_score(report['scores'],ref['accuracy']);blocks[tag]=report;allrows.extend(pred)
        overall=describe(allrows);exact_score(overall['scores'],prior['continuous'][fee]['accuracy'])
        bands={k:describe([r for r in allrows if band(r['raw_reverse'])==k]) for k in BANDS}
        if sum(v['count'] for v in bands.values())!=overall['count']:raise ValueError('Band coverage mismatch')
        out['fees'][fee]=dict(overall=overall,bands=bands,blocks=blocks)
        print(fee,{k:(v['count'],{n:round(s['accuracy'],5) if s['accuracy'] is not None else None for n,s in v['scores'].items()},v['paired']['anchor']) for k,v in bands.items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    p.add_argument('--prior-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if a.prior_sha256!=PRIOR_SHA:raise ValueError('Unexpected fixed M158 report digest')
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,checked(a.prior_report,a.prior_sha256),a.prior_sha256)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
