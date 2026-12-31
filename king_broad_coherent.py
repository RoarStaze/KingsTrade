"""M205: broad historical coherent unconditional prior comparison."""
import argparse,json
from pathlib import Path
from king_monotone_price import load,BLOCKS,sigmoid
from king_broad_reverse import PRIOR_SHA
from king_reverse_factorization import market_inputs,market_example,fit_reverse,decode,summarize
from king_coherent_last import paired_prior
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_source_direction import scores
from king_coinflip_diagnostic import paired_bootstrap
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts
from king_debit_cap import FEE,resized,replay
from king_joint_depth import predict_binary
from king_economic_weight import errors,paired_dollars
M138_SHA='c688e416866bef5376f76513b474351a3564adebbf3138b669b5b5a3664b65a3'
NAMES=('fresh_raw','coherent_raw','coherent_offset')

def design(row):
    x=market_inputs(row,8)
    if x is None:raise ValueError('Missing original market prices')
    z=paired_prior(row['options'])
    prior=z['yes'] if 'yes' in z else -z['no']
    return [prior,x[0]-prior,x[4]]

def make_forecast(train,target):
    x=[design(r) for r in train];y=[market_example(r,8)[1] for r in train]
    m=fit_anchor(x,y)
    if m is None:raise ValueError('Earlier unconditional fit unavailable')
    out={}
    for r in target:
        v=design(r)
        out[r['close']]=dict(yes=market_example(r,8)[1],fresh_raw=sigmoid(market_inputs(r,8)[0]),
                            coherent_raw=sigmoid(v[0]),coherent_offset=anchor_predict(v,m))
    return out

def forecast_summary(fc):
    y=[v['yes'] for v in fc.values()];d=[int(t//86400) for t in fc]
    p={k:[v[k] for v in fc.values()] for k in NAMES}
    return dict(scores={k:scores(y,v) for k,v in p.items()},
                paired={k:paired_bootstrap(y,p[k],p['fresh_raw'],d) for k in NAMES if k!='fresh_raw'})

def project(rows,fc,model):
    n,_,w,l=model;pred={k:[] for k in NAMES}
    for r in rows:
        x=market_inputs(r,n);variants={k:[] for k in NAMES}
        if x is not None:
            f=fc[r['close']]
            if sigmoid(x[0])!=f['fresh_raw']:raise ValueError('Resized market forecast mismatch')
            for o in r['options']:
                sw=predict_binary(w,o['x'][:n]);sl=predict_binary(l,o['x'][:n])
                for k in NAMES:
                    p=f[k] if o['side']=='yes' else 1-f[k]
                    s,c=decode(p,sw,sl)
                    variants[k].append(dict(o,s=s,p=c,unconditional=p))
        for k in NAMES:pred[k].append(dict(r,options=variants[k]))
    return pred

def value_summary(pred,ref):
    if json.loads(json.dumps(replay(pred['fresh_raw'])))!=ref['results']['raw_reverse']['replay']:
        raise ValueError('Exact M138 raw reverse comparison mismatch')
    return dict(results={k:summarize(v) for k,v in pred.items()},
                dollar_errors={k:errors(v) for k,v in pred.items()},
                paired_dollar={k:paired_dollars(pred['fresh_raw'],pred[k]) for k in NAMES if k!='fresh_raw'})

def run(root,r137,r138):
    rows,ev,cov=load(root)
    if cov!=r137['archive_coverage'] or cov!=r138['archive_coverage']:raise ValueError('Archive coverage mismatch')
    out=dict(scope='Reused historical predecision unconditional coherent prior with unchanged M138 outcome-conditional support heads. No actual orders, fills or independent evidence.',
             m137_sha=PRIOR_SHA,m138_sha=M138_SHA,archive_coverage=cov,blocks={},forecast={},continuous={},authorizes_orders=False,authorizes_promotion=False,no_trade=dict(trades=0,pnl=0.))
    forecasts={};allfc={}
    for tag,lo,hi in BLOCKS:
        if any('qualification' in r138['blocks'][tag][fee] for fee in FEE):
            if not all('qualification' in r138['blocks'][tag][fee] for fee in FEE):raise ValueError('Asymmetric reference qualification')
            continue
        a,b=ts(lo),ts(hi);tr=[r for r in rows if eligible_single(r,a)];ta=[r for r in rows if a<=r['close']<b]
        if len(tr)<500 or count_days(tr)<7:raise ValueError('Insufficient original forecast coverage')
        f=make_forecast(tr,ta)
        if set(f)&set(allfc):raise ValueError('Overlapping forecast calendar')
        forecasts[tag]=f;allfc.update(f);out['forecast'][tag]=dict(train=len(tr),target=len(ta),**forecast_summary(f))
    if len(allfc)!=18430:raise ValueError('Unexpected broad forecast universe')
    out['forecast']['continuous']=forecast_summary(allfc)
    for fee in FEE:
        rr=[resized(r,ev[r['close']],fee) for r in rows];allpred={k:[] for k in NAMES}
        for tag,lo,hi in BLOCKS:
            if tag not in forecasts:continue
            a,b=ts(lo),ts(hi);tr=[r for r in rr if r['options'] and eligible_single(r,a)];ta=[r for r in rr if a<=r['close']<b]
            ref=r138['blocks'][tag][fee]
            if len(tr)!=ref['train'] or len(ta)!=ref['target']:raise ValueError('M138 matched cohort mismatch')
            model=fit_reverse(tr,8)
            if model is None:raise ValueError('Earlier reverse fit unavailable')
            pred=project(ta,forecasts[tag],model)
            out['blocks'].setdefault(tag,{})[fee]=dict(train=len(tr),target=len(ta),**value_summary(pred,ref))
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in out['blocks'][tag][fee]['results'].items()},flush=True)
        out['continuous'][fee]=value_summary(allpred,r138['continuous'][fee])
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','m137-report','m138-report','output'):
        p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.m137_report,PRIOR_SHA),checked(a.m138_report,M138_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
