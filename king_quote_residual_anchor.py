"""M166: fixed broad fresh-minus-stale quote motion anchor, not entry proxy."""
import argparse,json
from pathlib import Path
from king_monotone_price import load,BLOCKS,sigmoid
from king_reverse_factorization import market_example,fit_reverse,summarize
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized,replay
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single
from king_paired_walkforward import ts
from king_broad_reverse import predict_with_prior
from king_broad_anchor import canonical_scores
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_source_direction import scores
from king_coinflip_diagnostic import band,BANDS,paired_bootstrap
PRIOR_SHA='40dcf783672aacc044e4d9895d44fab1308c6d4c5335cc1bdbba7172a38cfec4'
NAMES=('factorized','raw_reverse','quote_motion')

def features(x):
    if len(x)<2:raise ValueError('Missing normalized quote change')
    return [x[0],x[1]]

def compare(pred):
    raw=pred['raw_reverse'];motion=pred['quote_motion']
    def obs(rows):
        out=[]
        for r in rows:
            x,y=market_example(r,8)
            if x is None:continue
            o=r['options'][0];p=o['unconditional'];out.append((r['close'],y,p if o['side']=='yes' else 1-p))
        return out
    a,b=obs(raw),obs(motion)
    if [r[:2] for r in a]!=[r[:2] for r in b]:raise ValueError('Unmatched forecast populations')
    def describe(ix):
        y=[a[i][1] for i in ix];p=[a[i][2] for i in ix];q=[b[i][2] for i in ix];d=[int(a[i][0]//86400) for i in ix]
        return dict(count=len(ix),raw=scores(y,p),motion=scores(y,q),paired=paired_bootstrap(y,q,p,d))
    return dict(results={k:summarize(v) for k,v in pred.items()},forecast=describe(list(range(len(a)))),
                bands={k:describe([i for i,r in enumerate(a) if band(r[2])==k]) for k in BANDS},
                paired_value=paired(raw,motion))

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M158 coverage mismatch')
    out=dict(scope='Historical broad market quote-change proxy anchor, not independent evidence, entry quote or actual fills.',prior_sha=PRIOR_SHA,archive_coverage=cov,blocks={},continuous={},no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        allpred={k:[] for k in NAMES};r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b];ref=prior['blocks'][tag][fee]
            if (len(tr),len(ta))!=(ref['train'],ref['target']):raise ValueError('M158 cohort mismatch')
            if 'qualification' in ref:continue
            m=fit_reverse(tr,8);x,y=zip(*(market_example(p,8) for p in tr));q=fit_anchor([features(z) for z in x],y)
            if m is None or q is None:raise ValueError('M158 earlier support mismatch')
            n,_,w,l=m
            pred=dict(factorized=probabilities(ta,fit(tr,8)),raw_reverse=predict_with_prior(ta,n,w,l,lambda z:sigmoid(z[0])),
                      quote_motion=predict_with_prior(ta,n,w,l,lambda z:anchor_predict(features(z),q)))
            for k in ('factorized','raw_reverse'):
                if json.loads(json.dumps(replay(pred[k])))!=ref['results'][k]['replay']:raise ValueError('M158 comparator mismatch')
            if canonical_scores(pred['raw_reverse'])!=ref['accuracy']['raw_reverse']:raise ValueError('M158 raw forecast mismatch')
            r0=compare(pred);out['blocks'].setdefault(tag,{})[fee]=r0
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in r0['results'].items()},r0['forecast']['motion']['accuracy'],flush=True)
        if allpred['raw_reverse']:
            ref=prior['continuous'][fee]
            for k in ('factorized','raw_reverse'):
                if json.loads(json.dumps(replay(allpred[k])))!=ref['results'][k]['replay']:raise ValueError('M158 continuous comparator mismatch')
            if canonical_scores(allpred['raw_reverse'])!=ref['accuracy']['raw_reverse']:raise ValueError('M158 continuous forecast mismatch')
            out['continuous'][fee]=compare(allpred)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
