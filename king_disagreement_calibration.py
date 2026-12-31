"""M146: fixed lower-only excess-logit correction from prior out-of-fit predictions."""
import argparse,json,math
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from king_monotone_price import load,BLOCKS
from king_broad_reverse import PRIOR_SHA
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized,replay
from king_paired_calibration import correction,adjusted,positive_supported
from king_adverse_value import joint_ev
from king_reverse_factorization import summarize

SCALAR_SHA='d1a8a34fa92ff2bf9735e5dd0a13266a0dd74c0eb1485ac04aefe913a10f5c82'

def logit(p):
    if not math.isfinite(p) or not 0<=p<=1:raise ValueError('Invalid settlement forecast')
    p=max(.001,min(.999,p));return math.log(p/(1-p))

def excess(o):
    z=logit(o['p']);m=o['x'][0]
    if not math.isfinite(m):raise ValueError('Invalid market logit')
    return z,max(0.,z-m)

def points(rows,t):
    out=[];earlier=[r for r in rows if eligible_single(r,t)]
    for r in earlier:
        opts=[(joint_ev(o['s'],o['s']*o['p'],o['cost']),o['side'],o) for o in r['options']]
        if not opts:continue
        e,_,o=max(opts,key=lambda v:v[:2])
        if e>0 and o['supported']:
            z,x=excess(o);out.append(dict(close=r['close'],p=o['p'],won=o['won'],z=z,x=x))
    check=[{k:r[k] for k in ('close','p','won')} for r in out]
    if check!=positive_supported(earlier):raise ValueError('Original selected calibration sample mismatch')
    return out

def fit_offset(p):
    nd=len({int(r['close']//86400) for r in p});wins=sum(r['won'] for r in p)
    if len(p)<200 or nd<7 or min(wins,len(p)-wins)<20:return None
    z=np.array([r['z'] for r in p]);x=np.array([r['x'] for r in p]);y=np.array([r['won'] for r in p])
    a=np.column_stack((np.ones(len(p)),x))
    def loss(b):
        v=z+a@b;v2=expit(v)
        return float(np.sum(np.logaddexp(0,v)-y*v)+30*np.sum(b*b)),a.T@(v2-y)+60*b
    m=minimize(loss,np.zeros(2),method='L-BFGS-B',jac=True,bounds=((-3.,0.),(-1.,0.)))
    if not m.success or any(not math.isfinite(v) or v>0 for v in m.x):raise ValueError('Offset optimization failed')
    if loss(m.x)[0]>loss(np.zeros(2))[0]+1e-8:raise ValueError('Offset worsened fit objective')
    return tuple(float(v) for v in m.x)

def adjust(rows,b):
    if len(b)!=2 or any(not math.isfinite(v) or v>0 for v in b):raise ValueError('Lower-only correction required')
    out=[]
    for r in rows:
        opts=[]
        for o in r['options']:
            z,x=excess(o)
            p=o['p'] if b==(0.,0.) else min(o['p'],float(expit(z+b[0]+b[1]*x)))
            opts.append(dict(o,p=p))
        out.append(dict(r,options=opts))
    return out

def summary(p):
    return dict(results={k:summarize(r) for k,r in p.items()},paired={
        a+'_'+b:paired(p[a],p[b]) for a,b in (('base','scalar'),('base','excess'),('scalar','excess'))})

def run(root,prior,scalar):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('Unexpected archive coverage')
    out=dict(scope='Fixed lower-only disagreement conditional calibration. Reused historical support proxy, no actual fills or independent evidence.',
        prior_sha=PRIOR_SHA,scalar_sha=SCALAR_SHA,blocks={},continuous={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        history=[];allpred={k:[] for k in ('base','scalar','excess')};r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);train=[p for p in r if p['options'] and eligible_single(p,a)];target=[p for p in r if a<=p['close']<b]
            orig=prior['blocks'][tag][fee];block=dict(train=len(train),target=len(target));out['blocks'].setdefault(tag,{})[fee]=block
            if 'qualification' in orig:block['qualification']='PRIOR_BLOCK_UNQUALIFIED';continue
            if len(train)!=orig['train'] or len(target)!=orig['evaluation_markets'] or count_days(train)!=orig['train_days']:
                raise ValueError('Prior coverage mismatch')
            raw=probabilities(target,fit(train,8))
            if json.loads(json.dumps(replay(raw)))!=orig['results']['factorized']['replay']:raise ValueError('Baseline replay mismatch')
            p=points(history,a);nd=len({int(x['close']//86400) for x in p});wins=sum(x['won'] for x in p)
            s=correction(p) if nd>=5 else None;f=fit_offset(p);old=scalar['blocks'][tag][fee]
            if s!=old['shift'] or len(p)!=old['prior_positive_supported']:
                raise ValueError('Original scalar calibration mismatch')
            history.extend(raw)
            block.update(prior_supported=len(p),prior_days=nd,prior_wins=wins,scalar_offset=s,excess_offset=f)
            if f is None or s is None:block['qualification']='INSUFFICIENT_PRIOR_CALIBRATION';continue
            pred=dict(base=raw,scalar=adjusted(raw,s),excess=adjust(raw,f))
            if json.loads(json.dumps(replay(pred['scalar'])))!=old['corrected']['replay']:
                raise ValueError('Scalar replay mismatch')
            block.update(summary(pred))
            for k,v in pred.items():allpred[k].extend(v)
            print(tag,fee,f,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in block['results'].items()},flush=True)
        if allpred['base']:out['continuous'][fee]=summary(allpred)
        else:out['continuous'][fee]=dict(qualification='INSUFFICIENT_PRIOR_CALIBRATION')
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','scalar-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA),checked(a.scalar_report,SCALAR_SHA))
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
