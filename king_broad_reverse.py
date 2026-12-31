"""M138: broad chronological reverse factorization and directional accuracy comparison."""
import argparse,json,math
from statistics import mean
from pathlib import Path
from king_monotone_price import load,BLOCKS,sigmoid,cond_accuracy
from king_reverse_factorization import market_inputs,market_example,fit_reverse,decode,summarize
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,fit_binary,predict_binary
from king_debit_cap import FEE,resized,replay
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts

PRIOR_SHA='7babf4b99891bc8c01c77a67c4f50b051eb1a0687464fdbd40bd06bdb544c963'
NAMES=('factorized','raw_reverse','price_reverse','full_reverse')

def predict_with_prior(rows,n,w,l,prior):
    out=[]
    for r in rows:
        x=market_inputs(r,n);opts=[]
        if x is not None:
            yes=float(prior(x))
            if not math.isfinite(yes) or not 0<=yes<=1:raise ValueError('Invalid unconditional estimate')
            for o in r['options']:
                p=yes if o['side']=='yes' else 1-yes
                sw=predict_binary(w,o['x'][:n]);sl=predict_binary(l,o['x'][:n])
                s,c=decode(p,sw,sl)
                opts.append(dict(o,s=s,p=c,unconditional=p))
        out.append(dict(r,options=opts))
    return out

def market_accuracy(rows):
    y=[]
    for r in rows:
        if r['options']:
            o=r['options'][0];p=o['unconditional']
            y.append((int((p>=.5)==bool(o['won'])),(p-o['won'])**2))
    return dict(markets=len(y),accuracy=mean(z[0] for z in y) if y else None,brier=mean(z[1] for z in y) if y else None)

def price_model(rows):
    x=[];y=[]
    for r in rows:
        a,b=market_example(r,8)
        if a is not None:x.append([a[0]]);y.append(b)
    if len(y)<40 or min(sum(y),len(y)-sum(y))<10:return None
    return fit_binary(x,y,[1.]*len(y))

def summary(pred):
    out={}
    for k,r in pred.items():
        v=dict(summarize(r),supported_direction=cond_accuracy(r))
        if k!='factorized':v['unconditional']=market_accuracy(r)
        out[k]=v
    return dict(results=out,paired={k:paired(pred['factorized'],pred[k]) for k in NAMES if k!='factorized'})

def run(root,prior):
    rows,ev,cov=load(root);out=dict(scope='Broad historical earlier-only reverse factorization. Unconditional directional and size-conditioned print support outcomes, not actual fills or independent evidence.',
        prior_sha=PRIOR_SHA,archive_coverage=cov,blocks={},continuous={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    if cov!=prior['archive_coverage']:raise ValueError('Archive coverage mismatch')
    for fee in FEE:
        allpred={k:[] for k in NAMES};r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);train=[p for p in r if p['options'] and eligible_single(p,a)];target=[p for p in r if a<=p['close']<b]
            orig=prior['blocks'][tag][fee];block=dict(train=len(train),target=len(target))
            out['blocks'].setdefault(tag,{})[fee]=block
            if 'qualification' in orig:
                block['qualification']='PRIOR_BLOCK_UNQUALIFIED';continue
            if len(train)!=orig['train'] or len(target)!=orig['evaluation_markets'] or count_days(train)!=orig['train_days']:raise ValueError('Prior coverage mismatch')
            factorized=probabilities(target,fit(train,8))
            if json.loads(json.dumps(replay(factorized)))!=orig['results']['factorized']['replay']:
                raise ValueError('Exact prior factorized comparison failed')
            model=fit_reverse(train,8);price=price_model(train)
            if model is None or price is None:
                block['qualification']='INSUFFICIENT_REVERSE_SUPPORT_STATES';continue
            n,u,w,l=model
            pred=dict(factorized=factorized,
                raw_reverse=predict_with_prior(target,n,w,l,lambda x:sigmoid(x[0])),
                price_reverse=predict_with_prior(target,n,w,l,lambda x:predict_binary(price,x[:1])),
                full_reverse=predict_with_prior(target,n,w,l,lambda x:predict_binary(u,x)))
            block.update(summary(pred))
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],v.get('unconditional',{}).get('accuracy')) for k,v in block['results'].items()},flush=True)
        if allpred['factorized']:out['continuous'][fee]=summary(allpred)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
