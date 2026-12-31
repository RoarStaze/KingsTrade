"""M197: fixed robust prior-day settlement offset, four-minute historical replay."""
import argparse,json
from pathlib import Path
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized,replay
from king_frozen_economic_weight import PRIOR_SHA as M189_SHA
from king_day_experts import earlier_days,qualified
from king_economic_anchor import fit_anchor,apply_anchor
from king_robust_month_anchor import fit_group,batch_apply,describe
NAMES=('factorized','pooled_anchor','equal_day_anchor','robust_day_anchor')

def prior_day_groups(rows,t):
    return {k:v for k,v in earlier_days(rows,t).items() if qualified(v)}

def run(root,prior):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Earlier-day robust conditional offsets, historical reused four-minute cohort; not independent evidence or actual fills.',
             source_sha=SOURCE_SHA,m189_sha=M189_SHA,fees={},no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        pred={k:[] for k in NAMES};allbase=[];coverage={}
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo);tr0=[p for p in orig if eligible(p,t)];ta0=[p for p in orig if t<=p[0]['close']<t+86400]
            if len(tr0)<500 or days(tr0)<7:raise ValueError('Insufficient earlier coverage')
            tr=[resized(p[1],ev[p[1]['close']],fee) for p in tr0];tr=[p for p in tr if p['options']]
            ta=[resized(p[1],ev[p[1]['close']],fee) for p in ta0]
            if dict(train=len(tr),matched=len(ta))!=prior['fees'][fee]['coverage'][lo]:raise ValueError('M189 exact cohort mismatch')
            base=probabilities(ta,fit_fixed(tr));allbase.extend(base)
            groups=prior_day_groups(tr,t);info=dict(groups=sorted(groups),matched=len(ta))
            if len(groups)<5:
                coverage[lo]=dict(info,qualification='INSUFFICIENT_EARLIER_DAYS');continue
            p=dict(factorized=base,pooled_anchor=apply_anchor(base,fit_anchor(tr,0)),
                   equal_day_anchor=batch_apply(base,fit_group(groups,0.)),robust_day_anchor=batch_apply(base,fit_group(groups,20.)))
            coverage[lo]=info
            for k in NAMES:pred[k].extend(p[k])
            print(lo,fee,{k:(replay(v)['supported'],replay(v)['wins'],replay(v)['pnl']) for k,v in p.items()},flush=True)
        if json.loads(json.dumps(replay(allbase)))!=prior['fees'][fee]['results']['factorized']['replay']:
            raise ValueError('M189 exact baseline replay mismatch')
        out['fees'][fee]=dict(coverage=coverage,all_base=replay(allbase),continuous=describe(pred,"equal_day_anchor") if pred['factorized'] else None)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,M189_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
