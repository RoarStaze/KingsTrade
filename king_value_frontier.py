"""M174: fixed edge-bin support-proxy diagnostic, NOT a trading policy."""
import argparse,json,math
from pathlib import Path
import numpy as np
from scipy.special import expit
from king_monotone_price import load,BLOCKS,sigmoid
from king_reverse_factorization import market_example,fit_reverse
from king_broad_reverse import predict_with_prior
from king_broad_anchor import canonical_scores
from king_debit_cap import FEE,resized,replay
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single
from king_paired_walkforward import ts
from king_market_intercept import fit_intercept
BANDS=('nonpositive','up_to_1c','one_to_3c','three_to_5c','above_5c')
NAMES=('raw_reverse','intercept')

def band(e):
    if not math.isfinite(e):raise ValueError('Invalid expected edge')
    return BANDS[0] if e<=0 else BANDS[1] if e<=.01 else BANDS[2] if e<=.03 else BANDS[3] if e<=.05 else BANDS[4]

def maximum(rows):
    out=[]
    for r in rows:
        opts=[]
        for o in r['options']:
            s,p,c=o['s'],o['p'],o['cost'];e=s*(p-c)
            if not all(math.isfinite(v) for v in (s,p,c,e,o['qty'],o['debit'])) or not 0<=s<=1 or not 0<=p<=1 or not 0<c<1:raise ValueError('Invalid diagnostic input')
            opts.append((e,o['side'],o))
        if not opts:continue
        e,_,o=max(opts,key=lambda v:v[:2]);s=int(o['supported']);w=o['won'];q=o['qty'];n=q*w-o['debit'] if s else 0.
        out.append(dict(day=int(r['at']//86400),edge=e,supported=s,won=w,net=n,unit=(w-o['cost'])*s,qty=q,expected=q*e,spent=o['debit']*s))
    return out

def interval(rows):
    if not rows:return None
    d,idx=np.unique([r['day'] for r in rows],return_inverse=True)
    if len(d)<7:return None
    count=np.bincount(idx);v=np.bincount(idx,weights=[r['net'] for r in rows]);u=np.bincount(idx,weights=[r['unit'] for r in rows])
    rng=np.random.default_rng(174);ix=rng.integers(0,len(d),size=(2000,len(d)));den=count[ix].sum(1)
    return dict(net_per_proposal=np.quantile(v[ix].sum(1)/den,[.025,.975]).tolist(),unit_per_proposal=np.quantile(u[ix].sum(1)/den,[.025,.975]).tolist())

def metrics(rows):
    n=len(rows);s=sum(r['supported'] for r in rows);win=sum(r['supported']*r['won'] for r in rows);net=sum(r['net'] for r in rows);unit=sum(r['unit'] for r in rows)
    return dict(proposals=n,supported_prints=s,wins=win,days=len({r['day'] for r in rows}),sum_hypothetical_net=net,sum_unit_net=unit,spent=sum(r['spent'] for r in rows),
                expected=sum(r['expected'] for r in rows),net_per_proposal=net/n if n else None,net_per_supported=net/s if s else None,unit_per_proposal=unit/n if n else None,day_cluster_interval=interval(rows))

def describe(rows):
    r=maximum(rows)
    return dict(overall=metrics(r),bands={k:metrics([v for v in r if band(v['edge'])==k]) for k in BANDS})

def run(root,prior,sha):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M172 archive mismatch')
    out=dict(scope='Fixed per-market edge frontier diagnostic. No sequential trading or actual fills; no margin changes or promotion.',prior_sha=sha,archive_coverage=cov,blocks={},continuous={},authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        pred={k:[] for k in NAMES};r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            if tag not in prior['blocks'] or fee not in prior['blocks'][tag]:continue
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b]
            m=fit_reverse(tr,8);x,y=zip(*(market_example(p,8) for p in tr));b0=fit_intercept([v[0] for v in x],y)
            if m is None:raise ValueError('Missing M172 support model')
            n,_,w,l=m;pp=dict(raw_reverse=predict_with_prior(ta,n,w,l,lambda z:sigmoid(z[0])),intercept=predict_with_prior(ta,n,w,l,lambda z:float(expit(z[0]+b0))))
            ref=prior['blocks'][tag][fee]
            for k in NAMES:
                if json.loads(json.dumps(replay(pp[k])))!=ref['results'][k]['replay'] or canonical_scores(pp[k])!=ref['forecast']['scores'][k]:raise ValueError('M172 comparator mismatch')
                pred[k].extend(pp[k])
            out['blocks'].setdefault(tag,{})[fee]={k:describe(v) for k,v in pp.items()}
        if pred['raw_reverse']:
            for k in NAMES:
                if json.loads(json.dumps(replay(pred[k])))!=prior['continuous'][fee]['results'][k]['replay']:raise ValueError('M172 continuous comparator mismatch')
            q={k:describe(v) for k,v in pred.items()};out['continuous'][fee]=q
            print(fee,{k:{b:(v['proposals'],v['supported_prints'],round(v['sum_hypothetical_net'],5)) for b,v in x['bands'].items()} for k,x in q.items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    p.add_argument('--prior-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if a.prior_sha256!='8991a2014eb94e664f6f5aeb55a89d6c21ce9d84b61a1857a300d13c0939e984':raise ValueError('Expected fixed M172 digest')
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,a.prior_sha256),a.prior_sha256)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
