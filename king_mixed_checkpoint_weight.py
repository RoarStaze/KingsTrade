"""M192: fixed historical first economic opportunity with late weight sensitivity."""
import argparse,json
from pathlib import Path
from king_checkpoint_replay import SOURCE_SHA,MODES
from king_quote_calibration import checked
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized,replay
from king_daily_checkpoints import replay_daily
from king_economic_weight import NAMES,fit_conditional
from king_frozen_economic_weight import PRIOR_SHA as M189_SHA
M108_SHA='2d2b2664f86040afcf8922c6aace246f94c1cedb8ca63d3c9c33168b9f3f9abb'

def matched_pairs(a,b):
    if len(a)!=len(b) or any(r['close']!=s['close'] for r,s in zip(a,b)):raise ValueError('Unmatched checkpoint rows')
    return list(zip(a,b))

def run(root,original,late):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][0]['close']:[r['evidence'] for r in v] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Historical fixed first-opportunity sensitivity, reused archives, no actual fills or independent holdout.',
             source_sha=SOURCE_SHA,m108_sha=M108_SHA,m189_sha=M189_SHA,fees={},no_trade=dict(trades=0,pnl=0.),
             authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        early=[];after={k:[] for k in NAMES}
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo);train=[p for p in orig if eligible(p,t)];target=[p for p in orig if t<=p[0]['close']<t+86400]
            if len(train)<500 or days(train)<7 or dict(training=len(train),matched=len(target))!=original['daily_coverage'][lo]:
                raise ValueError('M108 cohort mismatch')
            for i in (0,1):
                tr=[resized(p[i],ev[p[0]['close']][i],fee) for p in train];tr=[r for r in tr if r['options']]
                ta=[resized(p[i],ev[p[0]['close']][i],fee) for p in target]
                n,s,w=fit_fixed(tr);p=probabilities(ta,(n,s,w))
                if i==0:early.extend(p)
                else:
                    if dict(train=len(tr),matched=len(ta))!=late['fees'][fee]['coverage'][lo]:raise ValueError('M189 cohort mismatch')
                    after['factorized'].extend(p)
                    for k,power in NAMES.items():
                        if k=='factorized':continue
                        m,_=fit_conditional(tr,power);after[k].extend(probabilities(ta,(n,s,m)))
        pairs=matched_pairs(early,after['factorized'])
        controls={k:replay_daily(pairs,v) for k,v in MODES.items()}
        if json.loads(json.dumps(controls))!=original['results'][fee]:raise ValueError('M108 exact replay mismatch')
        mixed={}
        for k,v in after.items():
            if json.loads(json.dumps(replay(v)))!=late['fees'][fee]['results'][k]['replay']:raise ValueError('M189 exact late-only replay mismatch')
            p=matched_pairs(early,v);mixed[k]=dict(first=replay_daily(p,(0,1)),late_only=replay_daily(p,(1,)))
        out['fees'][fee]=dict(controls=controls,mixed=mixed)
        print(fee,{k:{m:(v['supported'],v['wins'],v['pnl']) for m,v in z.items()} for k,z in mixed.items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','m108-report','m189-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.m108_report,M108_SHA),checked(a.m189_report,M189_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
