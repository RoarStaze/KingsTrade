"""M158: broad monthly expanding unit market-prior anchor stress."""
import argparse,json
from pathlib import Path
from king_monotone_price import load,BLOCKS,sigmoid
from king_reverse_factorization import market_example,fit_reverse,summarize
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,predict_binary
from king_debit_cap import FEE,resized,replay
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single
from king_paired_walkforward import ts
from king_broad_reverse import predict_with_prior,price_model,NAMES
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_source_direction import scores
PRIOR_SHA='c688e416866bef5376f76513b474351a3564adebbf3138b669b5b5a3664b65a3'
KEYS=(*NAMES,'anchor')

def canonical_scores(rows):
    ys=[];ps=[]
    for r in rows:
        x,y=market_example(r,8)
        if x is None:continue
        o=r['options'][0];p=o['unconditional']
        ys.append(y);ps.append(p if o['side']=='yes' else 1-p)
    return scores(ys,ps)

def compare(pred):
    return dict(results={k:summarize(v) for k,v in pred.items()},
                accuracy={k:canonical_scores(v) for k,v in pred.items() if k!='factorized'},
                paired={k:paired(pred['raw_reverse'],v) for k,v in pred.items() if k!='factorized'})

def exact(pred,ref):
    for k in NAMES:
        if json.loads(json.dumps(replay(pred[k])))!=ref[k]['replay']:
            raise ValueError('Exact M138 comparator mismatch: '+k)

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M138 archive coverage mismatch')
    out=dict(scope='Historical broad earlier-only common market prior anchor; not independent or actual fills.',prior_sha=PRIOR_SHA,archive_coverage=cov,blocks={},continuous={},authorizes_orders=False,authorizes_promotion=False,no_trade=dict(pnl=0.,trades=0))
    for fee in FEE:
        allpred={k:[] for k in KEYS};r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);train=[p for p in r if p['options'] and eligible_single(p,a)];target=[p for p in r if a<=p['close']<b]
            ref=prior['blocks'][tag][fee];block=dict(train=len(train),target=len(target));out['blocks'].setdefault(tag,{})[fee]=block
            if (len(train),len(target))!=(ref['train'],ref['target']):raise ValueError('M138 block mismatch')
            if 'qualification' in ref:
                block['qualification']='PRIOR_BLOCK_UNQUALIFIED';continue
            m=fit_reverse(train,8);price=price_model(train);xs,ys=zip(*(market_example(z,8) for z in train));anchor=fit_anchor(xs,ys)
            if m is None or price is None or anchor is None:raise ValueError('M138 qualified training unexpectedly insufficient')
            n,u,w,l=m
            pred=dict(factorized=probabilities(target,fit(train,8)),
                raw_reverse=predict_with_prior(target,n,w,l,lambda x:sigmoid(x[0])),
                price_reverse=predict_with_prior(target,n,w,l,lambda x:predict_binary(price,x[:1])),
                full_reverse=predict_with_prior(target,n,w,l,lambda x:predict_binary(u,x)),
                anchor=predict_with_prior(target,n,w,l,lambda x:anchor_predict(x,anchor)))
            exact(pred,ref['results']);block.update(compare(pred))
            for k in KEYS:allpred[k].extend(pred[k])
            print(tag,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],block['accuracy'].get(k,{}).get('accuracy')) for k,v in block['results'].items()},flush=True)
        if allpred['factorized']:
            exact(allpred,prior['continuous'][fee]['results'])
            out['continuous'][fee]=compare(allpred)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
