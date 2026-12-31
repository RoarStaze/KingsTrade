"""M193: fixed-calendar mixed first opportunity, historical-only."""
import argparse,json
from pathlib import Path
from king_checkpoint_replay import SOURCE_SHA,MODES
from king_quote_calibration import checked
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts,BLOCKS
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized,replay
from king_daily_checkpoints import replay_daily
from king_economic_weight import NAMES,fit_conditional
from king_mixed_checkpoint_weight import matched_pairs
M191_SHA='7a3fcbdcdf324e066997070295dc17807366a718f7a950f63049a2003c5049fb'

def run(root,prior):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][0]['close']:[r['evidence'] for r in v] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Historical fixed-calendar first opportunity, reused targets, not independent holdout or actual fills.',
             source_sha=SOURCE_SHA,m191_sha=M191_SHA,fees={},no_trade=dict(trades=0,pnl=0.),
             authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        early=[];after={k:[] for k in NAMES}
        for lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);train=[p for p in orig if eligible(p,a)];target=[p for p in orig if a<=p[0]['close']<b]
            if len(train)<500 or days(train)<7 or len(target)<200 or days(target)<4:raise ValueError('Insufficient earlier calendar')
            ref=prior['fees'][fee]['blocks'][lo]
            for i in (0,1):
                tr=[resized(p[i],ev[p[0]['close']][i],fee) for p in train];tr=[r for r in tr if r['options']]
                ta=[resized(p[i],ev[p[0]['close']][i],fee) for p in target]
                n,s,w=fit_fixed(tr);p=probabilities(ta,(n,s,w))
                if i==0:early.extend(p)
                else:
                    if len(tr)!=ref['train'] or len(ta)!=ref['matched']:raise ValueError('M191 cohort mismatch')
                    after['factorized'].extend(p)
                    for k,power in NAMES.items():
                        if k=='factorized':continue
                        m,_=fit_conditional(tr,power);after[k].extend(probabilities(ta,(n,s,m)))
        pairs=matched_pairs(early,after['factorized']);controls={k:replay_daily(pairs,v) for k,v in MODES.items()}
        mixed={}
        for k,v in after.items():
            if json.loads(json.dumps(replay(v)))!=prior['fees'][fee]['continuous']['results'][k]['replay']:raise ValueError('M191 late-only exact mismatch')
            p=matched_pairs(early,v);mixed[k]=dict(first=replay_daily(p,(0,1)),late_only=replay_daily(p,(1,)))
        out['fees'][fee]=dict(controls=controls,mixed=mixed)
        print(fee,{k:{m:(v['supported'],v['wins'],v['pnl']) for m,v in z.items()} for k,z in mixed.items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,M191_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
