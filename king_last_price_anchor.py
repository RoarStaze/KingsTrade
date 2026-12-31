"""M200: predecision same-side last-price conditional prior, historical research."""
import argparse,json,math
from pathlib import Path
from king_monotone_price import load,BLOCKS,sigmoid
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts,eligible,days
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized,replay
from king_reverse_factorization import summarize
from king_economic_weight import errors,paired_dollars,PRIOR_SHA
from king_conditional_price_band import conditional_scores
from king_economic_anchor import fit_anchor,apply_anchor
from king_robust_month_anchor import batch_apply,M190_SHA
from king_checkpoint_replay import SOURCE_SHA
from king_paired_joint import parse
from king_pooled_joint import fit_fixed
from king_anchored_day_experts import M197_SHA,M189_SHA
NAMES=('factorized','vwap_anchor','last_raw','last_anchor')

def last_logit(price):
    p=price-.01
    if not math.isfinite(p) or not 0<p<1:raise ValueError('Invalid recorded before-checkpoint last-price proxy')
    p=max(.001,min(.999,p))
    return math.log(p/(1-p))

def transform(rows):
    return [dict(r,options=[dict(o,x=[last_logit(o['price']),*o['x'][1:]]) for o in r['options']]) for r in rows]

def recover(base,changed):
    if len(base)!=len(changed):raise ValueError('Unmatched price transformation')
    out=[]
    for r,t in zip(base,changed):
        if r['close']!=t['close'] or len(r['options'])!=len(t['options']):raise ValueError('Unmatched price rows')
        opts=[]
        for a,b in zip(r['options'],t['options']):
            if any(a[k]!=b[k] for k in ('side','price','cost','qty','supported','won')):raise ValueError('Unmatched price option')
            opts.append(dict(a,p=b['p']))
        out.append(dict(r,options=opts))
    return out

def predictions(tr,base):
    altered=transform(base);last_raw=[dict(r,options=[dict(o,p=sigmoid(o['x'][0])) for o in r['options']]) for r in altered]
    return dict(factorized=base,vwap_anchor=apply_anchor(base,fit_anchor(tr,0)),
                last_raw=recover(base,last_raw),last_anchor=recover(base,batch_apply(altered,fit_anchor(transform(tr),0))))

def describe(pred):
    return dict(results={k:summarize(v) for k,v in pred.items()},conditional_scores={k:conditional_scores(v) for k,v in pred.items()},
                dollar_errors={k:errors(v) for k,v in pred.items()},
                paired_unit={k:paired(pred['vwap_anchor'],pred[k]) for k in pred if k!='vwap_anchor'},
                paired_dollar={k:paired_dollars(pred['vwap_anchor'],pred[k]) for k in pred if k!='vwap_anchor'})

def exact(pred,base,anchor):
    for k,a in (('factorized',base),('vwap_anchor',anchor)):
        if json.loads(json.dumps(replay(pred[k])))!=a:raise ValueError('Exact prior comparator mismatch '+k)

def check_reference(pred,ref):
    for k in NAMES:
        if json.loads(json.dumps(replay(pred[k])))!=ref["results"][k]["replay"]:raise ValueError("M200 exact comparator mismatch "+k)

def broad(root,prior,anchor,extra=None,ref200=None,names=NAMES):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage'] or cov!=anchor['archive_coverage']:raise ValueError('Broad coverage mismatch')
    out=dict(archive_coverage=cov,blocks={},continuous={})
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in rows];allpred={k:[] for k in names}
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b];ref=prior['blocks'][tag][fee]
            if 'qualification' in ref:continue
            if len(tr)!=ref['train'] or len(ta)!=ref['evaluation_markets'] or count_days(tr)!=ref['train_days']:raise ValueError('M137 cohort mismatch')
            base=probabilities(ta,fit(tr,8));p=predictions(tr,base);exact(p,ref['results']['factorized']['replay'],anchor['blocks'][tag][fee]['results']['anchor']['replay'])
            if ref200 is not None:check_reference(p,ref200['blocks'][tag][fee])
            if extra is not None:p.update(extra(tr,base))
            block=describe(p);out['blocks'].setdefault(tag,{})[fee]=block
            for k in names:allpred[k].extend(p[k])
            print('480',tag,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in block['results'].items()},flush=True)
        if allpred['factorized']:
            exact(allpred,prior['continuous'][fee]['results']['factorized']['replay'],anchor['continuous'][fee]['results']['anchor']['replay'])
            if ref200 is not None:check_reference(allpred,ref200['continuous'][fee])
            out['continuous'][fee]=describe(allpred)
    return out

def late(root,prior,anchor,extra=None,ref200=None,names=NAMES):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out={}
    for fee in FEE:
        pred={k:[] for k in names}
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo);tr0=[p for p in orig if eligible(p,t)];ta0=[p for p in orig if t<=p[0]['close']<t+86400]
            if len(tr0)<500 or days(tr0)<7:raise ValueError('Insufficient earlier coverage')
            tr=[resized(p[1],ev[p[1]['close']],fee) for p in tr0];tr=[p for p in tr if p['options']]
            ta=[resized(p[1],ev[p[1]['close']],fee) for p in ta0]
            if dict(train=len(tr),matched=len(ta))!=prior['fees'][fee]['coverage'][lo] or 'qualification' in anchor['fees'][fee]['coverage'][lo]:raise ValueError('M189/M197 cohort mismatch')
            base=probabilities(ta,fit_fixed(tr));p=predictions(tr,base)
            if extra is not None:p.update(extra(tr,base))
            for k in names:pred[k].extend(p[k])
            print('240',lo,fee,{k:(replay(v)['supported'],replay(v)['wins'],replay(v)['pnl']) for k,v in p.items()},flush=True)
        exact(pred,prior['fees'][fee]['results']['factorized']['replay'],anchor['fees'][fee]['continuous']['results']['pooled_anchor']['replay'])
        if ref200 is not None:check_reference(pred,ref200[fee])
        out[fee]=describe(pred)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','m137-report','m190-report','m189-report','m197-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=dict(scope='Side-specific last-price conditional prior on reused data, no actual fills or independent evidence.',
           m137_sha=PRIOR_SHA,m190_sha=M190_SHA,m189_sha=M189_SHA,m197_sha=M197_SHA,
           no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    r['broad480']=broad(a.archive_root,checked(a.m137_report,PRIOR_SHA),checked(a.m190_report,M190_SHA))
    r['late240']=late(a.archive_root,checked(a.m189_report,M189_SHA),checked(a.m197_report,M197_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
