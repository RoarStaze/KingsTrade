"""M187 offline diagnostic only: impossible hindsight counterfactuals.

These are deliberately not predictions or strategies. Labels enter ONLY
historical scoring, never a fitted model or a production decision.
"""
import argparse,json
from collections import defaultdict
from pathlib import Path
from king_vwap_displacement import load,M182_SHA
from king_own_flow_anchor import BLOCKS
from king_quote_calibration import checked
from king_reverse_factorization import market_inputs,fit_reverse,decode
from king_debit_cap import FEE,resized,replay
from king_joint_depth import predict_binary
from king_monotone_price import sigmoid
from king_aug_micro_context import eligible_single
from king_paired_walkforward import ts
from king_support_intensity import M185_SHA

NAMES=('raw','hindsight_support_only','hindsight_settlement_only','hindsight_both')

def relaxed_ceiling(rows):
    daily=defaultdict(float);n=0
    for r in rows:
        maximum=max((o['qty']-o['debit'] for o in r['options'] if o['supported'] and o['won']==1),default=0.)
        v=max(0.,maximum)
        n+=int(v>0);daily[int(r['close']//86400)]+=v
    return dict(markets_with_positive_supported_winner=n,relaxed_net_ceiling=sum(daily.values()),
                days_with_positive_ceiling=sum(v>0 for v in daily.values()))

def diagnostic_rows(rows,w,l):
    out={k:[] for k in NAMES}
    for r in rows:
        x=market_inputs(r,8);opts={k:[] for k in NAMES}
        if x is not None:
            p=sigmoid(x[0])
            for o in r['options']:
                z=p if o['side']=='yes' else 1-p
                sw=predict_binary(w,o['x'][:8]);sl=predict_binary(l,o['x'][:8])
                s,q=decode(z,sw,sl);a=float(o['supported']);y=float(o['won'])
                # Hindsight solely for nondeployable counterfactual attribution.
                for k,(ss,qq) in dict(raw=(s,q),hindsight_support_only=(a,q),
                    hindsight_settlement_only=(sw if y else sl,y),hindsight_both=(a,y)).items():
                    opts[k].append(dict(o,s=ss,p=qq))
        for k in NAMES:out[k].append(dict(r,options=opts[k]))
    return out

def describe(pred,ref):
    result={k:replay(v) for k,v in pred.items()}
    if json.loads(json.dumps(result['raw']))!=ref['results']['raw']['replay']:
        raise ValueError('M185 exact raw replay mismatch')
    ceiling=relaxed_ceiling(pred['raw'])
    if any(v['pnl']>ceiling['relaxed_net_ceiling']+1e-5 for v in result.values()):
        raise ValueError('Inconsistent relaxed ceiling')
    return dict(results=result,relaxed_hindsight_ceiling=ceiling)

def run(root,prior,reference):
    rows,_,ev,cov=load(root)
    if cov!=reference['source_archive'] or cov!=prior['source_archive'] or len(rows)!=prior['matched']:
        raise ValueError('Historical source mismatch')
    out=dict(scope='Impossible historical hindsight attribution, not tradeable predictions, actual fills or independently held-out returns.',
             source_archive=cov,prior_sha=M182_SHA,reference_sha=M185_SHA,matched=len(rows),blocks={},continuous={},
             authorizes_orders=False,authorizes_promotion=False,forecast_candidate=False,no_trade=dict(trades=0,pnl=0.))
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in rows];allpred={k:[] for k in NAMES}
        for lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b]
            old=prior['blocks'][lo][fee]
            if len(tr)!=old['train'] or len(ta)!=old['target'] or 'qualification' in old:raise ValueError('Prior cohort mismatch')
            m=fit_reverse(tr,8)
            if m is None:raise ValueError('Earlier baseline fit not qualified')
            _,_,w,l=m;pred=diagnostic_rows(ta,w,l);block=describe(pred,reference['blocks'][lo][fee]);out['blocks'].setdefault(lo,{})[fee]=block
            for k in NAMES:allpred[k].extend(pred[k])
            print(lo,fee,{k:(v['supported'],v['wins'],v['pnl']) for k,v in block['results'].items()},flush=True)
        out['continuous'][fee]=describe(allpred,reference['continuous'][fee])
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','m182-report','m185-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.m182_report,M182_SHA),checked(a.m185_report,M185_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
