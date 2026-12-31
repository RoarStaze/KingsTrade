"""M172: broad market-intercept attribution of richer anchors."""
import argparse,json
from pathlib import Path
from scipy.special import expit
from king_monotone_price import load,BLOCKS,sigmoid
from king_reverse_factorization import market_example,fit_reverse,summarize
from king_broad_reverse import predict_with_prior
from king_broad_anchor import canonical_scores
from king_common_dynamics import paired
from king_debit_cap import FEE,resized,replay
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single
from king_paired_walkforward import ts
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_quote_residual_anchor import features
from king_market_intercept import fit_intercept
from king_source_direction import scores
from king_coinflip_diagnostic import band,BANDS,paired_bootstrap
M158_SHA='40dcf783672aacc044e4d9895d44fab1308c6d4c5335cc1bdbba7172a38cfec4'
M166_SHA='bfa2788a97ee8d8e14585aaa84d93f77d3f82819e799540d5b4f3c7494a1bf36'
NAMES=('raw_reverse','intercept','anchor','quote_motion')

def obs(rows):
    out=[]
    for r in rows:
        x,y=market_example(r,8)
        if x is None:continue
        o=r['options'][0];p=o['unconditional'];out.append((r['close'],y,p if o['side']=='yes' else 1-p))
    return out

def describe(pred):
    x={k:obs(v) for k,v in pred.items()};raw=x['raw_reverse']
    if any([r[:2] for r in v]!=[r[:2] for r in raw] for v in x.values()):raise ValueError('Unmatched forecasts')
    def case(ix):
        y=[raw[i][1] for i in ix];d=[raw[i][0]//86400 for i in ix];p={k:[v[i][2] for i in ix] for k,v in x.items()}
        return dict(count=len(ix),scores={k:scores(y,v) for k,v in p.items()},
                    paired={k:paired_bootstrap(y,v,p['raw_reverse'],d) for k,v in p.items() if k!='raw_reverse'},
                    paired_vs_intercept={k:paired_bootstrap(y,p[k],p['intercept'],d) for k in ('anchor','quote_motion')})
    return dict(results={k:summarize(v) for k,v in pred.items()},forecast=case(list(range(len(raw)))),
                bands={k:case([i for i,z in enumerate(raw) if band(z[2])==k]) for k in BANDS},
                paired_value={k:paired(pred['intercept'],pred[k]) for k in ('anchor','quote_motion','raw_reverse')})

def exact(pred,ref,ref2):
    for k in ('raw_reverse','anchor'):
        if json.loads(json.dumps(replay(pred[k])))!=ref['results'][k]['replay'] or canonical_scores(pred[k])!=ref['accuracy'][k]:raise ValueError('M158 comparator mismatch')
    if json.loads(json.dumps(replay(pred['quote_motion'])))!=ref2['results']['quote_motion']['replay'] or canonical_scores(pred['quote_motion'])!=ref2['forecast']['motion']:raise ValueError('M166 comparator mismatch')

def run(root,prior,other):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage'] or cov!=other['archive_coverage']:raise ValueError('Archive coverage mismatch')
    out=dict(scope='Reused historical broad intercept attribution, not actual orders or fill proof.',archive_coverage=cov,prior_sha=M158_SHA,motion_sha=M166_SHA,blocks={},continuous={},authorizes_orders=False,authorizes_promotion=False,no_trade=dict(trades=0,pnl=0.))
    for fee in FEE:
        allpred={k:[] for k in NAMES};r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b];ref=prior['blocks'][tag][fee]
            if (len(tr),len(ta))!=(ref['train'],ref['target']):raise ValueError('M158 cohort mismatch')
            if 'qualification' in ref:continue
            m=fit_reverse(tr,8);x,y=zip(*(market_example(p,8) for p in tr));b0=fit_intercept([v[0] for v in x],y);c=fit_anchor(x,y);q=fit_anchor([features(v) for v in x],y)
            if m is None or c is None or q is None:raise ValueError('M158 qualified fit mismatch')
            n,_,w,l=m
            pred=dict(raw_reverse=predict_with_prior(ta,n,w,l,lambda z:sigmoid(z[0])),
                      intercept=predict_with_prior(ta,n,w,l,lambda z:float(expit(z[0]+b0))),
                      anchor=predict_with_prior(ta,n,w,l,lambda z:anchor_predict(z,c)),
                      quote_motion=predict_with_prior(ta,n,w,l,lambda z:anchor_predict(features(z),q)))
            exact(pred,ref,other['blocks'][tag][fee]);block=describe(pred);block['shift']=b0;out['blocks'].setdefault(tag,{})[fee]=block
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,b0,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],block['forecast']['scores'][k]['accuracy']) for k,v in block['results'].items()},flush=True)
        if allpred['raw_reverse']:
            exact(allpred,prior['continuous'][fee],other['continuous'][fee]);out['continuous'][fee]=describe(allpred)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','motion-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,M158_SHA),checked(a.motion_report,M166_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
