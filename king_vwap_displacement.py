"""M185: historical causal VWAP displacement, unchanged settlement replay."""
import argparse
import json
from pathlib import Path
from scipy.special import expit
from king_pooled_joint import SPECS,stamp,make_row
from king_quote_calibration import checked
from king_paired_walkforward import ts
from king_own_flow_anchor import TOKENS,BLOCKS,values
from king_monotone_price import sigmoid
from king_reverse_factorization import market_example,market_inputs,fit_reverse,decode,summarize
from king_joint_depth import predict_binary
from king_debit_cap import FEE,resized,replay
from king_aug_micro_context import eligible_single
from king_market_intercept import fit_intercept
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_source_direction import scores
from king_coinflip_diagnostic import paired_bootstrap
from king_common_dynamics import paired

M182_SHA='8ec27d4d401e2fac07abc1d90ccee870ab257baa7c402624b2d8bd371ec2ef9f'
M183_SHA='97ae9554bfd8bfe76885cd3bc6afc1b26a2b15d80a3addcf578273712a850c3c'
NAMES=('raw','intercept','vwap15','vwap60')

def displacement(flow):
    values(flow)
    a,b=flow[0],flow[16]
    if not -1<=a<=1 or not -1<=b<=1:
        raise ValueError('Invalid causal VWAP displacement')
    return dict(vwap15=a,vwap60=b)

def load(root,extract=displacement):
    rows=[];src={};ev={};seen=set();cov={}
    for name,sha,lo,hi,count,_ in SPECS:
        if not any(name.startswith(k) for k in TOKENS):continue
        d=checked(root/('KalshiEdge_BTC480_'+name+'.json'),sha)
        raw=[x for z in d['days'].values() for x in z['data']]
        if len(raw)!=count:raise ValueError('Original archive coverage mismatch')
        cov[name]=dict(count=count,sha=sha)
        for item in raw:
            ticker=item['row']['ticker']
            e=item['evidence'] if 'evidence' in item else d['evidence'][ticker]
            r=make_row(item,e,stamp(lo),stamp(hi))
            c=r['close']
            if ticker in seen or c in src:raise ValueError('Duplicate historical market')
            seen.add(ticker);src[c]=extract(item["flow"])
            if r['options']:rows.append(r);ev[c]=e
    if len(src)!=5422 or len(cov)!=2 or len(rows)!=5418:
        raise ValueError('Unexpected historical cohort')
    return sorted(rows,key=lambda r:r['close']),src,ev,cov

def predict(rows,src,b0,mods,w,l):
    out={k:[] for k in NAMES};fc=[]
    for r in rows:
        x=market_inputs(r,8);opts={k:[] for k in out}
        if x is not None:
            p=dict(raw=sigmoid(x[0]),intercept=float(expit(x[0]+b0)))
            p.update({k:anchor_predict([x[0],src[r['close']][k]],m) for k,m in mods.items()})
            fc.append(dict(close=r['close'],yes=market_example(r,8)[1],**p))
            st=[(o,predict_binary(w,o['x'][:8]),predict_binary(l,o['x'][:8])) for o in r['options']]
            for k,q in p.items():
                for o,sw,sl in st:
                    z=q if o['side']=='yes' else 1-q;s,u=decode(z,sw,sl);opts[k].append(dict(o,s=s,p=u))
        for k in out:out[k].append(dict(r,options=opts[k]))
    return out,fc

def exact(pred,fc,reference):
    y=[z['yes'] for z in fc]
    for k in ('raw','intercept'):
        if json.loads(json.dumps(replay(pred[k])))!=reference['results'][k]['replay'] or scores(y,[z[k] for z in fc])!=reference['accuracy'][k]:
            raise ValueError('M183 exact comparator mismatch: '+k)

def describe(pred,fc):
    y=[z['yes'] for z in fc];d=[z['close']//86400 for z in fc];p=[z['intercept'] for z in fc]
    return dict(results={k:summarize(v) for k,v in pred.items()},accuracy={k:scores(y,[z[k] for z in fc]) for k in NAMES},
                paired_forecast={k:paired_bootstrap(y,[z[k] for z in fc],p,d) for k in NAMES if k!='intercept'},
                paired_value={k:paired(pred['intercept'],v) for k,v in pred.items() if k!='intercept'})

def run(root,prior,reference):
    rows,src,ev,cov=load(root)
    if cov!=prior['source_archive'] or len(rows)!=prior['matched']:
        raise ValueError('M182 source mismatch')
    out=dict(scope='Historical causal VWAP-minus-fresh-quote ablation; print support proxies, not independent holdout or actual fills.',
             prior_sha=M182_SHA,reference_sha=M183_SHA,source_archive=cov,matched=len(rows),blocks={},continuous={},
             authorizes_orders=False,authorizes_promotion=False,no_trade=dict(trades=0,pnl=0.))
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in rows];allpred={k:[] for k in NAMES};fc=[]
        for lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b]
            old=prior['blocks'][lo][fee]
            if len(tr)!=old['train'] or len(ta)!=old['target'] or 'qualification' in old:
                raise ValueError('M182 cohort mismatch')
            x,y=zip(*(market_example(p,8) for p in tr))
            b0=fit_intercept([z[0] for z in x],y);m=fit_reverse(tr,8)
            mods={k:fit_anchor([[z[0],src[p['close']][k]] for p,z in zip(tr,x)],y) for k in NAMES[2:]}
            if m is None or any(v is None for v in mods.values()):raise ValueError('Insufficient earlier fit')
            _,_,w,l=m;pred,f=predict(ta,src,b0,mods,w,l)
            exact(pred,f,reference['blocks'][lo][fee])
            block=describe(pred,f);out['blocks'].setdefault(lo,{})[fee]=block
            fc.extend(f)
            for k in NAMES:allpred[k].extend(pred[k])
            print(lo,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],block['accuracy'][k]['accuracy']) for k,v in block['results'].items()},flush=True)
        if fc:
            exact(allpred,fc,reference['continuous'][fee]);out['continuous'][fee]=describe(allpred,fc)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','m182-report','m183-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.m182_report,M182_SHA),checked(a.m183_report,M183_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
