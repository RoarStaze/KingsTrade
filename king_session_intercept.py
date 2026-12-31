"""M176: fixed partially pooled UTC decision-session market intercept."""
import argparse,json,math
from pathlib import Path
import numpy as np
from scipy.special import expit
from scipy.optimize import minimize
from king_octnov_usd_forecast import load as load_oct,align,BLOCKS as OCT_BLOCKS,SOURCE_SHA
from king_monotone_price import load,BLOCKS,sigmoid
from king_quote_calibration import checked
from king_paired_walkforward import ts
from king_reverse_factorization import market_example,market_inputs,fit_reverse,decode,summarize
from king_broad_anchor import canonical_scores
from king_broad_intercept import obs
from king_common_dynamics import paired
from king_joint_depth import predict_binary
from king_debit_cap import FEE,resized,replay
from king_aug_micro_context import eligible_single
from king_market_intercept import fit_intercept
from king_source_direction import scores
from king_coinflip_diagnostic import band,BANDS,paired_bootstrap
OCT_SHA='2b1747d8df69e92ebbe9ac2b4dd3f0ab5a23c1fba77dd0e604565c8c0ea2f954'
NAMES=('raw','intercept','session')

def session(at):
    if not math.isfinite(at):raise ValueError('Invalid decision timestamp')
    return int(at%86400//21600)

def fit_session(x,y,t):
    x=np.asarray(x,float);y=np.asarray(y,float)
    if x.shape!=y.shape or len(t)!=len(x) or len(y)<40 or min(y.sum(),len(y)-y.sum())<10:raise ValueError('Invalid earlier session fit')
    z=np.column_stack((np.ones(len(x)),np.eye(4)[[session(v) for v in t]]))
    def obj(b):
        q=x+z@b
        return float(np.sum(np.logaddexp(0,q)-y*q)+30*(b@b)),z.T@(expit(q)-y)+60*b
    m=minimize(obj,np.zeros(5),jac=True,method='L-BFGS-B')
    if not m.success or not np.isfinite(m.x).all():raise ValueError('Session fit failed')
    return m.x

def session_probability(x,t,m):return float(expit(x+m[0]+m[1+session(t)]))

def desc(rows):
    y=[r['yes'] for r in rows];d=[int(r['close']//86400) for r in rows]
    return dict(count=len(rows),scores={k:scores(y,[r[k] for r in rows]) for k in NAMES},
                paired={k:paired_bootstrap(y,[r['session'] for r in rows],[r[k] for r in rows],d) for k in ('raw','intercept')})

def forecast_only(path,prior):
    data=load_oct(path);r=align(data);allpred=[];out=dict(blocks={})
    for lo,hi in OCT_BLOCKS:
        if lo not in prior['blocks']:continue
        a,b=ts(lo),ts(hi);tr=[p for p in r if p['close']<a and p['receipt']<a-1800];ta=[p for p in r if a<=p['close']<b]
        x=[p['logit'] for p in tr];y=[p['yes'] for p in tr];t=[p['at'] for p in tr]
        b0=fit_intercept(x,y);m=fit_session(x,y,t)
        q=[dict(p,intercept=float(expit(p['logit']+b0)),session=session_probability(p['logit'],p['at'],m)) for p in ta]
        z=desc(q)
        for k in ('raw','intercept'):
            if z['scores'][k]!=prior['blocks'][lo]['scores'][k]:raise ValueError('M171 comparator mismatch')
        out['blocks'][lo]=dict(parameters=m.tolist(),forecast=z);allpred.extend(q)
    o=desc(allpred)
    for k in ('raw','intercept'):
        if o['scores'][k]!=prior['overall']['scores'][k]:raise ValueError('M171 overall comparator mismatch')
    out['overall']=o;out['bands']={k:desc([p for p in allpred if band(p['raw'])==k]) for k in BANDS}
    return out

def predict(rows,b0,m,w,l):
    pred={k:[] for k in NAMES};fc=[]
    for r in rows:
        x=market_inputs(r,8);opts={k:[] for k in pred}
        if x is not None:
            p=dict(raw=sigmoid(x[0]),intercept=float(expit(x[0]+b0)),session=session_probability(x[0],r['at'],m))
            st=[(o,predict_binary(w,o['x'][:8]),predict_binary(l,o['x'][:8])) for o in r['options']]
            for k,q in p.items():
                for o,sw,sl in st:
                    u=q if o['side']=='yes' else 1-q;s,v=decode(u,sw,sl);opts[k].append(dict(o,s=s,p=v,unconditional=u))
            # Match canonical complement rounding of historical comparator.
            fc.append(dict(close=r['close'],yes=market_example(r,8)[1],**{k:opts[k][0]['unconditional'] if opts[k][0]['side']=='yes' else 1-opts[k][0]['unconditional'] for k in pred}))
        for k in pred:pred[k].append(dict(r,options=opts[k]))
    return pred,fc

def compare(pred,fc):
    return dict(results={k:summarize(v) for k,v in pred.items()},forecast=desc(fc),
                bands={k:desc([v for v in fc if band(v['raw'])==k]) for k in BANDS},
                paired_value={k:paired(pred['session'],pred[k]) for k in ('raw','intercept')})

def broad(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M172 archive coverage mismatch')
    out=dict(blocks={},continuous={})
    for fee in FEE:
        allpred={k:[] for k in NAMES};fc=[];r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            if tag not in prior['blocks'] or fee not in prior['blocks'][tag]:continue
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b]
            xy=[market_example(p,8) for p in tr];x=[z[0] for z,_ in xy];y=[v for _,v in xy];t=[p['at'] for p in tr]
            b0=fit_intercept(x,y);m=fit_session(x,y,t);s=fit_reverse(tr,8)
            if s is None:raise ValueError('M172 support mismatch')
            _,_,w,l=s;pred,f=predict(ta,b0,m,w,l);ref=prior['blocks'][tag][fee]
            for k,k0 in (('raw','raw_reverse'),('intercept','intercept')):
                if json.loads(json.dumps(replay(pred[k])))!=ref['results'][k0]['replay'] or canonical_scores(pred[k])!=ref['forecast']['scores'][k0]:raise ValueError('M172 exact comparator mismatch')
            block=compare(pred,f);block['parameters']=m.tolist();out['blocks'].setdefault(tag,{})[fee]=block;fc.extend(f)
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in block['results'].items()},flush=True)
        if fc:
            ref=prior['continuous'][fee]
            for k,k0 in (('raw','raw_reverse'),('intercept','intercept')):
                if json.loads(json.dumps(replay(allpred[k])))!=ref['results'][k0]['replay'] or canonical_scores(allpred[k])!=ref['forecast']['scores'][k0]:raise ValueError('M172 exact continuous comparator mismatch')
            out['continuous'][fee]=compare(allpred,fc)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','oct-archive','oct-report','broad-report','output'):p.add_argument('--'+k,required=True,type=Path)
    p.add_argument('--broad-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if a.broad_sha256!='8991a2014eb94e664f6f5aeb55a89d6c21ce9d84b61a1857a300d13c0939e984':raise ValueError('Expected fixed M172 digest')
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=dict(scope='Historical fixed UTC decision-session calibration, reused labels, no actual fills or promotion.',oct_sha=OCT_SHA,broad_sha=a.broad_sha256,
           oct=forecast_only(a.oct_archive,checked(a.oct_report,OCT_SHA)),broad=broad(a.archive_root,checked(a.broad_report,a.broad_sha256)),authorizes_orders=False,authorizes_promotion=False)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
