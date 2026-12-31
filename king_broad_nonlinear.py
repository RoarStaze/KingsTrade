"""M139: one fixed low-capacity nonlinear settlement prior on the broad archive."""
import argparse,json
from pathlib import Path
from king_broad_reverse import market_accuracy,predict_with_prior
from king_monotone_price import load,BLOCKS,sigmoid,cond_accuracy
from king_reverse_factorization import market_example,fit_reverse,summarize
from king_joint_depth import predict_binary
from king_common_dynamics import paired
from king_debit_cap import FEE,resized,replay
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts

PARAMS=dict(max_iter=100,max_depth=2,max_leaf_nodes=4,min_samples_leaf=100,learning_rate=.05,
            l2_regularization=10,early_stopping=False,random_state=42)
NAMES=('raw_reverse','full_reverse','nonlinear_reverse')

def fit_nonlinear(rows):
    from sklearn.ensemble import HistGradientBoostingClassifier
    x=[];y=[]
    for r in rows:
        a,b=market_example(r,8)
        if a is not None:x.append(a);y.append(b)
    if len(y)<1000 or min(sum(y),len(y)-sum(y))<20:return None
    return HistGradientBoostingClassifier(**PARAMS).fit(x,y)

def summary(pred):
    return dict(results={k:dict(summarize(r),supported_direction=cond_accuracy(r),unconditional=market_accuracy(r)) for k,r in pred.items()},
                paired={k:paired(pred[k],pred['nonlinear_reverse']) for k in NAMES[:-1]})

def run(root,prior,sha):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('Archive coverage mismatch')
    out=dict(scope='Fixed nonlinear complementary probability on reused historical print support proxies; no actual fills or independent evidence.',
        prior_sha=sha,params=PARAMS,archive_coverage=cov,blocks={},continuous={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        allpred={k:[] for k in NAMES};r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);train=[p for p in r if p['options'] and eligible_single(p,a)];target=[p for p in r if a<=p['close']<b]
            orig=prior['blocks'][tag][fee];block=dict(train=len(train),target=len(target));out['blocks'].setdefault(tag,{})[fee]=block
            if 'qualification' in orig:block['qualification']='PRIOR_BLOCK_UNQUALIFIED';continue
            if len(train)!=orig['train'] or len(target)!=orig['target']:raise ValueError('Prior coverage mismatch')
            model=fit_reverse(train,8);tree=fit_nonlinear(train)
            if model is None or tree is None:block['qualification']='INSUFFICIENT_MARKET_STATES';continue
            n,u,w,l=model
            pred=dict(raw_reverse=predict_with_prior(target,n,w,l,lambda x:sigmoid(x[0])),
                full_reverse=predict_with_prior(target,n,w,l,lambda x:predict_binary(u,x)),
                nonlinear_reverse=predict_with_prior(target,n,w,l,lambda x:float(tree.predict_proba([x])[0,1])))
            for k in ('raw_reverse','full_reverse'):
                if json.loads(json.dumps(replay(pred[k])))!=orig['results'][k]['replay']:
                    raise ValueError('Prior reverse comparator mismatch')
            block.update(summary(pred))
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],v['unconditional']['accuracy']) for k,v in block['results'].items()},flush=True)
        if allpred['raw_reverse']:out['continuous'][fee]=summary(allpred)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    p.add_argument('--prior-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,checked(a.prior_report,a.prior_sha256),a.prior_sha256)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
