"""M163: prior-only label-free gap correction inside a market-logit anchor."""
import argparse,json,math
from pathlib import Path
from king_monotone_price import load,BLOCKS,sigmoid
from king_reverse_factorization import market_example,market_inputs,fit_reverse,decode,summarize
from king_broad_anchor import canonical_scores
from king_common_dynamics import paired
from king_joint_depth import predict_binary
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_debit_cap import FEE,resized
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts
from king_quote_calibration import checked
from king_gap_bias_diagnostic import evaluation,summarize as source_summary
from king_coinflip_diagnostic import paired_bootstrap
PRIOR_SHA='fb70b9327ee1efd953f4f394b8d3ced14babdc4c3f582446f449ec7e02b1e5a2'
NAMES=('raw','gap_anchor','corrected_anchor')

def decision_day(r):return int(r['at']//86400)*86400

def matched_rows(rows):
    data=[]
    for r in rows:
        x,y=market_example(r,8)
        if x is None:continue
        p=sigmoid(x[0])
        if r['options'][0]['side']=='no':p=1-(1-p)
        data.append(dict(close=r['close'],day=decision_day(r),yes=y,raw_quote=p,gap=x[4]))
    pred,cov=evaluation(data)
    shifts={d['close']:cov[str(d['day'])]['offset'] for d in pred}
    if len(shifts)!=len(pred) or any(v is None or not math.isfinite(v) for v in shifts.values()):
        raise ValueError('Invalid matched historical offset')
    return pred,cov,shifts

def choice_features(row,shift,corrected):
    x=market_inputs(row,8)
    if x is None or not math.isfinite(shift):raise ValueError('Invalid anchor input')
    return [x[0],x[4]-shift if corrected else x[4]]

def model_fit(train,shifts):
    y=[market_example(r,8)[1] for r in train]
    m=fit_reverse(train,8)
    raw=fit_anchor([choice_features(r,shifts[r['close']],False) for r in train],y)
    corrected=fit_anchor([choice_features(r,shifts[r['close']],True) for r in train],y)
    if m is None or raw is None or corrected is None:return None
    _,_,w,l=m
    return raw,corrected,w,l

def predict(rows,shifts,m):
    raw,corrected,w,l=m;out={k:[] for k in NAMES}
    for r in rows:
        x=choice_features(r,shifts[r['close']],False);z=choice_features(r,shifts[r['close']],True)
        estimates=dict(raw=sigmoid(x[0]),gap_anchor=anchor_predict(x,raw),corrected_anchor=anchor_predict(z,corrected))
        st=[(o,predict_binary(w,o['x'][:8]),predict_binary(l,o['x'][:8])) for o in r['options']]
        for k,p in estimates.items():
            opts=[]
            for o,sw,sl in st:
                u=p if o['side']=='yes' else 1-p
                s,q=decode(u,sw,sl);opts.append(dict(o,s=s,p=q,unconditional=u))
            out[k].append(dict(r,options=opts))
    return out

def compare(pred):
    raw=pred['raw'];labels=[];days=[];ref=[]
    def yes_p(r):
        o=r['options'][0];p=o['unconditional']
        return p if o['side']=='yes' else 1-p
    for r in raw:
        labels.append(market_example(r,8)[1]);days.append(decision_day(r));ref.append(yes_p(r))
    out=dict(results={k:summarize(v) for k,v in pred.items()},accuracy={k:canonical_scores(v) for k,v in pred.items()},
             paired_value={k:paired(raw,v) for k,v in pred.items() if k!='raw'},paired_forecast={})
    for k,v in pred.items():
        if k=='raw':continue
        if [r['close'] for r in raw]!=[r['close'] for r in v]:raise ValueError('Unmatched scored population')
        out['paired_forecast'][k]=paired_bootstrap(labels,[yes_p(r) for r in v],ref,days)
    out['paired_forecast']['corrected_vs_gap']=paired_bootstrap(labels,[yes_p(r) for r in pred['corrected_anchor']],[yes_p(r) for r in pred['gap_anchor']],days)
    return out

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M162 archive coverage mismatch')
    out=dict(scope='Historical earlier-only gap location correction in market anchor. Reused labels, print support proxies, not independent or actual fills.',prior_sha=PRIOR_SHA,archive_coverage=cov,blocks={},continuous={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in rows];pred0,coverage,shifts=matched_rows(r)
        ref=prior['results'][fee]
        if coverage!=ref['coverage']:raise ValueError('M162 earlier offset coverage mismatch')
        eligible=[p for p in r if p['close'] in shifts]
        allpred={k:[] for k in NAMES};matched=[]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi)
            if tag not in ref['blocks']:continue
            rr=ref['blocks'][tag];t0=[p for p in pred0 if a<=p['close']<b]
            if source_summary(t0)!=rr['matched']:raise ValueError('M162 matched forecast mismatch')
            matched.extend(t0)
            train=[p for p in eligible if eligible_single(p,a)];target=[p for p in eligible if a<=p['close']<b]
            block=dict(train=len(train),train_days=count_days(train),target=len(target),target_days=count_days(target));out['blocks'].setdefault(tag,{})[fee]=block
            if len(target)!=rr['matched']['count']:raise ValueError('M162 matched cohort size mismatch')
            if len(train)<1000 or count_days(train)<7 or len(target)<200 or count_days(target)<4:
                block['qualification']='INSUFFICIENT_MATCHED_COVERAGE';continue
            m=model_fit(train,shifts)
            if m is None:block['qualification']='INSUFFICIENT_MATCHED_SUPPORT_STATES';continue
            pred=predict(target,shifts,m)
            if canonical_scores(pred['raw'])!=rr['matched']['scores']['raw_quote']:raise ValueError('M162 raw score mismatch')
            block.update(compare(pred))
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],block['accuracy'][k]['accuracy']) for k,v in block['results'].items()},flush=True)
        if source_summary(matched)!=ref['overall']:raise ValueError('M162 continuous matched mismatch')
        if allpred['raw']:out['continuous'][fee]=compare(allpred)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
