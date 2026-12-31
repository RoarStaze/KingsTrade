"""M188: fixed economic-sensitivity training weights for historical settlement replay."""
import argparse,json,math
from pathlib import Path
from statistics import mean
from king_monotone_price import load,BLOCKS
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,fit_binary
from king_debit_cap import FEE,resized,replay
from king_reverse_factorization import summarize
from king_conditional_price_band import conditional_scores
from structural import paired_ci

PRIOR_SHA='7babf4b99891bc8c01c77a67c4f50b051eb1a0687464fdbd40bd06bdb544c963'
NAMES={'factorized':0,'quantity':1,'quantity_squared':2}

def economic_weights(base,qty,power):
    if power not in (0,1,2) or len(base)!=len(qty) or not base:
        raise ValueError('Invalid weight design')
    if any(not math.isfinite(w) or w<=0 for w in base) or any(not math.isfinite(q) or not 0<q<=10 for q in qty):
        raise ValueError('Invalid causal quantity or market weight')
    if power==0:return list(base)
    w=[b*q**power for b,q in zip(base,qty)];scale=sum(base)/sum(w)
    return [v*scale for v in w]

def fit_conditional(rows,power):
    xs=[];ys=[];w=[];q=[]
    for r in rows:
        a=[o for o in r['options'] if o['supported']]
        for o in a:
            xs.append(o['x'][:8]);ys.append(o['won']);w.append(1/len(a));q.append(o['qty'])
    v=economic_weights(w,q,power);m=fit_binary(xs,ys,v)
    if m is None:raise ValueError('Insufficient earlier conditional fit')
    eff=sum(v)**2/sum(z*z for z in v)
    return m,dict(rows=len(ys),weight_mass=sum(v),effective_rows=eff,largest_weight=max(v))

def side_error(o,conditional):
    if conditional:
        return (o['qty']*(o['p']-o['won']))**2
    truth=o['qty']*(o['won']-o['cost']) if o['supported'] else 0.
    pred=o['qty']*o['s']*(o['p']-o['cost'])
    return (pred-truth)**2

def errors(rows):
    c=[];j=[]
    for r in rows:
        a=r['options'];b=[o for o in a if o['supported']]
        if a:j.append(mean(side_error(o,False) for o in a))
        if b:c.append(mean(side_error(o,True) for o in b))
    return dict(conditional_dollar_mse=mean(c) if c else None,joint_dollar_mse=mean(j) if j else None)

def paired_dollars(a,b):
    if len(a)!=len(b):raise ValueError('Unmatched rows')
    days=[];diff=[]
    for r,s in zip(a,b):
        if r['close']!=s['close'] or len(r['options'])!=len(s['options']):raise ValueError('Unmatched markets')
        v=[]
        for o,p in zip(r['options'],s['options']):
            if any(o[k]!=p[k] for k in ('side','qty','cost','supported','won')):raise ValueError('Unmatched option')
            v.append(side_error(p,False)-side_error(o,False))
        if v:days.append(dict(observed=r['close']));diff.append(mean(v))
    return paired_ci(days,diff)

def describe(pred,reference):
    if json.loads(json.dumps(replay(pred['factorized'])))!=reference['results']['factorized']['replay']:
        raise ValueError('M137 exact comparator mismatch')
    return dict(results={k:summarize(v) for k,v in pred.items()},
                conditional_scores={k:conditional_scores(v) for k,v in pred.items()},
                dollar_errors={k:errors(v) for k,v in pred.items()},
                paired_unit={k:paired(pred['factorized'],pred[k]) for k in NAMES if k!='factorized'},
                paired_dollar={k:paired_dollars(pred['factorized'],pred[k]) for k in NAMES if k!='factorized'})

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('M137 archive coverage mismatch')
    out=dict(scope='Historical fixed economic training weights; unchanged trade-support model and fee-inclusive replay, no independent holdout or actual fills.',
             archive_coverage=cov,prior_sha=PRIOR_SHA,blocks={},continuous={},no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in rows];allpred={k:[] for k in NAMES}
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b];ref=prior['blocks'][tag][fee]
            if 'qualification' in ref:continue
            if len(tr)!=ref['train'] or len(ta)!=ref['evaluation_markets'] or count_days(tr)!=ref['train_days']:raise ValueError('M137 cohort mismatch')
            n,s,w=fit(tr,8);pred={'factorized':probabilities(ta,(n,s,w))};meta={}
            for k,power in NAMES.items():
                if k=='factorized':continue
                m,meta[k]=fit_conditional(tr,power);pred[k]=probabilities(ta,(n,s,m))
            block=describe(pred,ref);block['weight_fit']=meta;out['blocks'].setdefault(tag,{})[fee]=block
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],block['dollar_errors'][k]['joint_dollar_mse']) for k,v in block['results'].items()},flush=True)
        if allpred['factorized']:out['continuous'][fee]=describe(allpred,prior['continuous'][fee])
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
