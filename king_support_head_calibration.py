"""M167: earlier out-of-fold support-head intercept calibration."""
import argparse,json,math
from pathlib import Path
import numpy as np
from scipy.special import expit,logit
from scipy.optimize import brentq
from king_monotone_price import load,BLOCKS,sigmoid
from king_reverse_factorization import market_inputs,fit_reverse,decode,summarize
from king_common_dynamics import paired
from king_joint_depth import predict_binary
from king_debit_cap import FEE,resized,replay
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single
from king_paired_walkforward import ts
from king_broad_anchor import canonical_scores
PRIOR_SHA='40dcf783672aacc044e4d9895d44fab1308c6d4c5335cc1bdbba7172a38cfec4'

def p_logit(p):
    if not math.isfinite(p) or not 0<=p<=1:raise ValueError('Invalid support probability')
    return float(logit(np.clip(p,1e-6,1-1e-6)))

def shift_probability(p,b):
    if not math.isfinite(b):raise ValueError('Invalid intercept')
    return float(expit(p_logit(p)+b))

def fit_shift(prior,cut):
    shifts={};details={}
    for y in (0,1):
        data=[r for r in prior if r['won']==y and r['receipt']<cut-1800]
        n=len(data);days=len({int(r['receipt']//86400) for r in data});wins=sum(r['supported'] for r in data)
        details[str(y)]=dict(count=n,days=days,supported=wins)
        if n<1000 or days<7 or min(wins,n-wins)<20:return None,details
        x=np.array([p_logit(r['p']) for r in data]);t=np.array([r['supported'] for r in data]);w=np.array([r['weight'] for r in data])
        if not np.isfinite(w).all() or np.any(w<=0):raise ValueError('Invalid prior weight')
        def derivative(b):return float(np.dot(w,expit(x+b)-t)+60*b)
        limit=float(w.sum()/60+1)
        b=float(brentq(derivative,-limit,limit))
        shifts[y]=b;details[str(y)]['shift']=b
    return shifts,details

def predict(rows,w,l,shifts=None):
    pred=[];audit=[]
    for r in rows:
        x=market_inputs(r,8);opts=[]
        if x is not None:
            p=sigmoid(x[0]);groups={v:sum(o['won']==v for o in r['options']) for v in (0,1)}
            for o in r['options']:
                sw=predict_binary(w,o['x'][:8]);sl=predict_binary(l,o['x'][:8])
                # Both heads derived without choosing a head by target outcome.
                if shifts is not None:sw,sl=shift_probability(sw,shifts[1]),shift_probability(sl,shifts[0])
                u=p if o['side']=='yes' else 1-p;s,b=decode(u,sw,sl)
                opts.append(dict(o,s=s,p=b,unconditional=u))
                # Outcomes used only for evaluation / subsequent eligible OOF calibration.
                y=o['won'];audit.append(dict(close=r['close'],receipt=r['receipt'],side=o['side'],won=y,supported=int(o['supported']),p=sw if y else sl,weight=1/groups[y]))
        pred.append(dict(r,options=opts))
    return pred,audit

def head_scores(audit):
    out={}
    for y in (0,1):
        r=[q for q in audit if q['won']==y];p=np.array([q['p'] for q in r]);t=np.array([q['supported'] for q in r]);w=np.array([q['weight'] for q in r])
        z=np.clip(p,1e-6,1-1e-6)
        out[str(y)]=dict(count=len(r),observed=float(np.average(t,weights=w)),predicted=float(np.average(p,weights=w)),
                         brier=float(np.average((p-t)**2,weights=w)),logloss=float(np.average(-(t*np.log(z)+(1-t)*np.log1p(-z)),weights=w)))
    return out

def comparison(base,corrected,ba,ca):
    if [(r['close'],r['side'],r['won'],r['supported'],r['weight']) for r in ba]!=[(r['close'],r['side'],r['won'],r['supported'],r['weight']) for r in ca]:raise ValueError('Unmatched head outcomes')
    return dict(results=dict(raw=summarize(base),calibrated=summarize(corrected)),head_scores=dict(raw=head_scores(ba),calibrated=head_scores(ca)),
                accuracy=canonical_scores(base),paired_value=paired(base,corrected))

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M158 archive coverage mismatch')
    out=dict(scope='Historical strictly earlier OOF support-head calibration only, no independent evidence or actual fills.',prior_sha=PRIOR_SHA,archive_coverage=cov,blocks={},continuous={},no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        history=[];allbase=[];raw=[];corr=[];ba=[];ca=[]
        r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b];ref=prior['blocks'][tag][fee]
            if (len(tr),len(ta))!=(ref['train'],ref['target']):raise ValueError('M158 cohort mismatch')
            if 'qualification' in ref:continue
            m=fit_reverse(tr,8)
            if m is None:raise ValueError('M158 earlier support mismatch')
            _,_,w,l=m;base,audit=predict(ta,w,l)
            if json.loads(json.dumps(replay(base)))!=ref['results']['raw_reverse']['replay'] or canonical_scores(base)!=ref['accuracy']['raw_reverse']:raise ValueError('M158 raw comparator mismatch')
            allbase.extend(base);b0,details=fit_shift(history,a);history.extend(audit)
            block=dict(prior_calibration=details,target=len(ta));out['blocks'].setdefault(tag,{})[fee]=block
            if b0 is None:block['qualification']='INSUFFICIENT_EARLIER_HEAD_OOF';continue
            q,qa=predict(ta,w,l,b0)
            block.update(comparison(base,q,audit,qa));raw.extend(base);corr.extend(q);ba.extend(audit);ca.extend(qa)
            print(tag,fee,details,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in block['results'].items()},flush=True)
        ref=prior['continuous'][fee]
        if json.loads(json.dumps(replay(allbase)))!=ref['results']['raw_reverse']['replay'] or canonical_scores(allbase)!=ref['accuracy']['raw_reverse']:raise ValueError('M158 raw continuous mismatch')
        if raw:out['continuous'][fee]=comparison(raw,corr,ba,ca)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
