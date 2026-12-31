"""M140: fixed one-month recency weighting on broad earlier-only historical support."""
import argparse,json,math
from pathlib import Path
from king_monotone_price import load,BLOCKS,cond_accuracy
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,fit_binary
from king_reverse_factorization import summarize
from king_debit_cap import resized,replay,FEE
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts

HALF_LIFE_SECONDS=30*86400
PRIOR_SHA='7babf4b99891bc8c01c77a67c4f50b051eb1a0687464fdbd40bd06bdb544c963'
NAMES=('factorized','recency')

def market_weight(close,t):
    if not math.isfinite(close) or not math.isfinite(t) or close>=t:raise ValueError('Non-earlier weight')
    return 2**(-(t-close)/HALF_LIFE_SECONDS)

def normalize(w,total):
    if not w:return []
    if not math.isfinite(total) or total<=0 or any(not math.isfinite(v) or v<=0 for v in w):raise ValueError('Invalid weights')
    s=sum(w)
    return [v*total/s for v in w]

def weighted_samples(rows,t):
    sx=[];sy=[];sw=[];cx=[];cy=[];cw=[];ns=nc=0
    for r in rows:
        if not r['options']:continue
        if not eligible_single(r,t):raise ValueError('Receipt embargo violated')
        w=market_weight(r['close'],t);ns+=1
        valid=[o for o in r['options'] if o['supported']]
        for o in r['options']:
            sx.append(o['x'][:8]);sy.append(int(o['supported']));sw.append(w/len(r['options']))
        if valid:nc+=1
        for o in valid:
            cx.append(o['x'][:8]);cy.append(o['won']);cw.append(w/len(valid))
    return (sx,sy,normalize(sw,ns)),(cx,cy,normalize(cw,nc))

def fit_recency(train,t):
    s,c=weighted_samples(train,t);a,b=fit_binary(*s),fit_binary(*c)
    if a is None or b is None:return None
    return 8,a,b

def eff(rows,t):
    w=[market_weight(r['close'],t) for r in rows if r['options']]
    return (sum(w)**2/sum(x*x for x in w)) if w else 0.

def summary(pred):
    return dict(results={k:dict(summarize(r),supported_direction=cond_accuracy(r)) for k,r in pred.items()},
                paired=paired(pred['factorized'],pred['recency']))

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('Unexpected archive coverage')
    out=dict(scope='Exponential recency weighted historical print support proxies, no actual fills or independent proof.',
        prior_sha=PRIOR_SHA,half_life_seconds=HALF_LIFE_SECONDS,archive_coverage=cov,blocks={},continuous={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        allpred={k:[] for k in NAMES};r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);train=[p for p in r if p['options'] and eligible_single(p,a)];target=[p for p in r if a<=p['close']<b]
            orig=prior['blocks'][tag][fee];block=dict(train=len(train),target=len(target));out['blocks'].setdefault(tag,{})[fee]=block
            if 'qualification' in orig:block['qualification']='PRIOR_BLOCK_UNQUALIFIED';continue
            if len(train)!=orig['train'] or len(target)!=orig['evaluation_markets'] or count_days(train)!=orig['train_days']:
                raise ValueError('Prior coverage mismatch')
            b=probabilities(target,fit(train,8))
            if json.loads(json.dumps(replay(b)))!=orig['results']['factorized']['replay']:raise ValueError('Exact prior factorized comparison failed')
            m=fit_recency(train,a)
            if m is None:block['qualification']='INSUFFICIENT_WEIGHTED_LABELS';continue
            p=probabilities(target,m);pred=dict(factorized=b,recency=p)
            block.update(summary(pred),effective_market_weight_count=eff(train,a))
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,round(block['effective_market_weight_count'],1),{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in block['results'].items()},flush=True)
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
