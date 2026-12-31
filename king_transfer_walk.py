"""M101: fixed expanding-calendar horizon-transfer robustness research."""
from pathlib import Path
import argparse,json
from king_transfer import auxiliary,add_horizon,fit_transfer
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts,BLOCKS
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_debit_cap import resized,replay
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities,quality,diagnostic
from king_common_dynamics import paired
from king_debit_attribution import tape,metrics
from collections import defaultdict
from king_paired_attribution import group,EDGES

def reconcile(tape_totals,r):
    if any(round(tape_totals[z],5)!=r[z] for z in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')

def run(root):
    aux,coverage=auxiliary(root)
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected paired policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    if {r['close'] for r in aux}&{x[1]['close'] for x in orig}:raise ValueError('Aux overlap')
    out=dict(scope='Fixed uncorrected multi-horizon transfer on reused expanding 240 targets, no actual fills or independent holdout.',auxiliary=len(aux),coverage=coverage,blocks={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for lo,hi in BLOCKS:
        t=ts(lo);tr0=[x for x in orig if eligible(x,t)];ta0=[x for x in orig if t<=x[0]['close']<ts(hi)]
        if len(tr0)<500 or days(tr0)<7 or len(ta0)<200 or days(ta0)<4:raise ValueError('Insufficient fixed cohort')
        tr=[resized(x[1],ev[x[1]['close']],'centicent') for x in tr0];tr=[x for x in tr if x['options']];ta=[resized(x[1],ev[x[1]['close']],'centicent') for x in ta0]
        a=probabilities(ta,fit_fixed(tr));b=probabilities([add_horizon(x,240) for x in ta],fit_transfer(aux,[add_horizon(x,240) for x in tr]))
        o=dict(train=len(tr),markets=len(ta),results={},quality={},diagnostic={},concentration={},paired=paired(a,b))
        for k,rr in (('base',a),('transfer',b)):
            r=replay(rr);events=tape(rr);tape_totals=metrics(events)
            reconcile(tape_totals,r)
            p=defaultdict(list)
            for e in events:p[group(e['price'])].append(e)
            o['results'][k]=r;o['quality'][k]=quality(rr);o['diagnostic'][k]=diagnostic(rr);o['concentration'][k]=dict(overall=tape_totals,price={f'{x:.1f}-{y:.1f}':metrics(p[f'{x:.1f}-{y:.1f}']) for x,y in zip(EDGES,EDGES[1:])})
        out['blocks'][lo]=o
        print(lo,len(tr),len(ta),{k:{z:r[z] for z in ('intents','supported','wins','pnl','spent','drawdown','expected')} for k,r in o['results'].items()},o['concentration']['transfer']['overall']['net_without_biggest_win'],flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external report path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
