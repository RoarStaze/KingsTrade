"""M182: archived predecision own-contract flow anchor ablations."""
import argparse,json,math
from datetime import datetime
from pathlib import Path
from scipy.special import expit
from king_pooled_joint import SPECS
from king_monotone_price import load,sigmoid
from king_quote_calibration import checked
from king_paired_walkforward import ts
from king_reverse_factorization import market_example,fit_reverse,market_inputs,decode,summarize
from king_joint_depth import probabilities,predict_binary
from king_common_dynamics import fit,paired
from king_debit_cap import FEE,resized
from king_aug_micro_context import eligible_single,count_days
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_market_intercept import fit_intercept
from king_source_direction import scores
from king_coinflip_diagnostic import paired_bootstrap
TOKENS=('Feb_Recipe','March_Flow')
BLOCKS=(('2026-02-15','2026-03-01'),('2026-03-01','2026-03-15'),('2026-03-15','2026-04-01'))
NAMES=('base','raw','intercept','flow15','flow60')

def values(flow):
    if len(flow)!=24 or not all(math.isfinite(v) for v in flow) or any(not -1<=flow[i]<=1 for i in (1,9,17)):
        raise ValueError('Invalid fixed earlier print flow vector')
    return dict(flow15=flow[1],flow60=flow[17])

def source(root):
    src={};coverage={}
    for name,sha,lo,hi,count,_ in SPECS:
        if not any(name.startswith(k) for k in TOKENS):continue
        d=checked(root/('KalshiEdge_BTC480_'+name+'.json'),sha)
        raw=[x for z in d['days'].values() for x in z['data']]
        if len(raw)!=count:raise ValueError('Original archive coverage mismatch')
        coverage[name]=dict(count=count,sha=sha)
        for r in raw:
            c=datetime.fromisoformat(r['row']['close']).timestamp()
            if not ts(lo)<=c<ts(hi) or c in src:raise ValueError('Unmatched own-flow close')
            src[c]=values(r['flow'])
    if len(src)!=5422 or len(coverage)!=2:raise ValueError('Unexpected flow archive')
    return src,coverage

def predict(rows,src,b0,mods,w,l):
    out={k:[] for k in NAMES if k!='base'};fc=[]
    for r in rows:
        x=market_inputs(r,8);opts={k:[] for k in out}
        if x is not None:
            p=dict(raw=sigmoid(x[0]),intercept=float(expit(x[0]+b0)))
            p.update({k:anchor_predict([x[0],src[r['close']][k]],m) for k,m in mods.items()})
            fc.append(dict(close=r['close'],yes=market_example(r,8)[1],**p))
            st=[(o,predict_binary(w,o['x'][:8]),predict_binary(l,o['x'][:8])) for o in r['options']]
            for k,q in p.items():
                for o,sw,sl in st:
                    z=q if o['side']=='yes' else 1-q;s,u=decode(z,sw,sl);opts[k].append(dict(o,p=u,s=s))
        for k in out:out[k].append(dict(r,options=opts[k]))
    return out,fc

def describe(pred,fc):
    y=[r['yes'] for r in fc];d=[r['close']//86400 for r in fc];p=[r['intercept'] for r in fc]
    return dict(results={k:summarize(v) for k,v in pred.items()},accuracy={k:scores(y,[r[k] for r in fc]) for k in NAMES if k!='base'},
                paired_forecast={k:paired_bootstrap(y,[r[k] for r in fc],p,d) for k in ('raw','flow15','flow60')},
                paired_value={k:paired(pred['intercept'],v) for k,v in pred.items() if k!='intercept'})

def run(root):
    src,sc=source(root);rows,ev,cov=load(root);matched=[r for r in rows if r['close'] in src]
    if len(matched)!=sum(cov[k]['matched'] for k in sc):raise ValueError('M70 exact flow coverage mismatch')
    out=dict(scope='Historical predecision own contract flow, size-specific print support proxies, no actual fills or promotion.',source_archive=sc,matched=len(matched),continuous={},blocks={},authorizes_orders=False,authorizes_promotion=False,no_trade=dict(trades=0,pnl=0.))
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in matched];allpred={k:[] for k in NAMES};fc=[]
        for lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b]
            n=sum(bool(p['options']) for p in ta);nd=count_days([p for p in ta if p['options']])
            block=dict(train=len(tr),train_days=count_days(tr),target=len(ta),feasible=n,target_days=nd);out['blocks'].setdefault(lo,{})[fee]=block
            if len(tr)<1000 or count_days(tr)<7 or n<200 or nd<4:block['qualification']='INSUFFICIENT_MATCHED_COVERAGE';continue
            x,y=zip(*(market_example(p,8) for p in tr));b0=fit_intercept([z[0] for z in x],y);m=fit_reverse(tr,8)
            mods={k:fit_anchor([[z[0],src[p['close']][k]] for p,z in zip(tr,x)],y) for k in ('flow15','flow60')}
            if m is None or any(v is None for v in mods.values()):block['qualification']='INSUFFICIENT_EARLIER_LABELS';continue
            _,_,w,l=m;pred,f=predict(ta,src,b0,mods,w,l);pred['base']=probabilities(ta,fit(tr,8))
            block.update(describe(pred,f));fc.extend(f)
            for k in NAMES:allpred[k].extend(pred[k])
            print(lo,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],block['accuracy'].get(k,{}).get('accuracy')) for k,v in block['results'].items()},flush=True)
        if fc:out['continuous'][fee]=describe(allpred,fc)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
