"""M160: fixed normalized strike-gap probability ablation."""
import argparse,json,math
from pathlib import Path
from scipy.special import ndtr
from king_monotone_price import load,BLOCKS,sigmoid
from king_reverse_factorization import market_example,fit_reverse,summarize
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,fit_binary,predict_binary
from king_debit_cap import FEE,resized,replay
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single
from king_paired_walkforward import ts
from king_broad_reverse import predict_with_prior
from king_broad_anchor import canonical_scores
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_coinflip_diagnostic import band,BANDS,paired_bootstrap
PRIOR_SHA='40dcf783672aacc044e4d9895d44fab1308c6d4c5335cc1bdbba7172a38cfec4'
NAMES=('factorized','raw_reverse','gap_normal','gap_logistic','gap_anchor')

def priors(train):
    xs,ys=zip(*(market_example(r,8) for r in train))
    if len(ys)<40 or min(sum(ys),len(ys)-sum(ys))<10:raise ValueError('Insufficient earlier structural observations')
    gap=fit_binary([[x[4]] for x in xs],ys,[1.]*len(ys))
    anchor=fit_anchor([[x[0],x[4]] for x in xs],ys)
    if gap is None or anchor is None:raise ValueError('Invalid structural training')
    return dict(raw_reverse=lambda x:sigmoid(x[0]),gap_normal=lambda x:float(ndtr(x[4])),
                gap_logistic=lambda x:predict_binary(gap,[x[4]]),gap_anchor=lambda x:anchor_predict([x[0],x[4]],anchor))

def exact(pred,ref):
    for k in ('factorized','raw_reverse'):
        if json.loads(json.dumps(replay(pred[k])))!=ref['results'][k]['replay']:raise ValueError('M158 control mismatch: '+k)
    if canonical_scores(pred['raw_reverse'])!=ref['accuracy']['raw_reverse']:raise ValueError('M158 raw forecast mismatch')

def compare(pred):
    out=dict(results={k:summarize(v) for k,v in pred.items()},
             accuracy={k:canonical_scores(v) for k,v in pred.items() if k!='factorized'},
             paired={k:paired(pred['raw_reverse'],v) for k,v in pred.items() if k.startswith('gap_')})
    # Every feasible market is scored once with exact canonical YES orientation.
    cold=[]
    for row in pred['raw_reverse']:
        x,y=market_example(row,8)
        if x is None:continue
        cold.append((row['close'],y,sigmoid(x[0])))
    out['bands']={}
    for name in BANDS:
        mask=[i for i,(_,_,p) in enumerate(cold) if band(p)==name]
        y=[cold[i][1] for i in mask];raw=[cold[i][2] for i in mask];days=[cold[i][0]//86400 for i in mask]
        group=dict(count=len(mask),paired={})
        for k in ('gap_normal','gap_logistic','gap_anchor'):
            arr=[]
            for r in pred[k]:
                if not r['options']:continue
                o=r['options'][0];p=o['unconditional'];arr.append((r['close'],p if o['side']=='yes' else 1-p))
            if [z[0] for z in arr]!=[z[0] for z in cold]:raise ValueError('Unmatched structural forecast')
            group['paired'][k]=paired_bootstrap(y,[arr[i][1] for i in mask],raw,days)
        out['bands'][name]=group
    return out

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M158 coverage mismatch')
    out=dict(scope='Fixed structural gap historical diagnostic, no actual fills, independent evidence or promotion.',prior_sha=PRIOR_SHA,archive_coverage=cov,blocks={},continuous={},authorizes_orders=False,authorizes_promotion=False,no_trade=dict(trades=0,pnl=0.))
    for fee in FEE:
        allpred={k:[] for k in NAMES};r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b];ref=prior['blocks'][tag][fee]
            if (len(tr),len(ta))!=(ref['train'],ref['target']):raise ValueError('M158 cohort mismatch')
            if 'qualification' in ref:continue
            m=fit_reverse(tr,8)
            if m is None:raise ValueError('M158 earlier support mismatch')
            n,_,w,l=m;pred=dict(factorized=probabilities(ta,fit(tr,8)))
            for k,fn in priors(tr).items():pred[k]=predict_with_prior(ta,n,w,l,fn)
            exact(pred,ref);block=compare(pred);out['blocks'].setdefault(tag,{})[fee]=block
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],block['accuracy'].get(k,{}).get('accuracy')) for k,v in block['results'].items()},flush=True)
        if allpred['factorized']:
            exact(allpred,prior['continuous'][fee]);out['continuous'][fee]=compare(allpred)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
