"""M189: fixed economic weighting at the earlier-tested four-minute horizon."""
import argparse,json
from pathlib import Path
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized,replay
from king_reverse_factorization import summarize
from king_conditional_price_band import conditional_scores
from king_economic_weight import NAMES,fit_conditional,errors,paired_dollars
from king_common_dynamics import paired
PRIOR_SHA='5fdf0da40baa8b648d3b7d242a5de257005c2f4bc7a3c141c1c84af82e454462'

def split(rows,t):
    return [x for x in rows if eligible(x,t)],[x for x in rows if t<=x[0]['close']<t+86400]

def run(root,prior):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:
        raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Four-minute fixed daily historical weight sensitivity, not independent holdout or actual fills.',
             source_sha=SOURCE_SHA,prior_sha=PRIOR_SHA,fees={},no_trade=dict(trades=0,pnl=0.),
             authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        pred={k:[] for k in NAMES};coverage={}
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';tr0,ta0=split(orig,ts(lo))
            if len(tr0)<500 or days(tr0)<7:raise ValueError('Insufficient earlier coverage')
            tr=[resized(x[1],ev[x[1]['close']],fee) for x in tr0];tr=[x for x in tr if x['options']]
            ta=[resized(x[1],ev[x[1]['close']],fee) for x in ta0]
            meta=dict(train=len(tr),matched=len(ta))
            if fee=='centicent' and meta!=prior['daily_coverage'][lo]:raise ValueError('M104 exact daily cohort mismatch')
            n,s,w=fit_fixed(tr);p={'factorized':probabilities(ta,(n,s,w))}
            for k,power in NAMES.items():
                if k=='factorized':continue
                m,_=fit_conditional(tr,power);p[k]=probabilities(ta,(n,s,m))
            for k in NAMES:pred[k].extend(p[k])
            coverage[lo]=meta
            print(lo,fee,{k:(replay(v)['supported'],replay(v)['pnl']) for k,v in p.items()},flush=True)
        if fee=='centicent' and json.loads(json.dumps(replay(pred['factorized'])))!=prior['results']['base']:
            raise ValueError('M104 exact continuous baseline mismatch')
        out['fees'][fee]=dict(coverage=coverage,results={k:summarize(v) for k,v in pred.items()},
             conditional_scores={k:conditional_scores(v) for k,v in pred.items()},
             dollar_errors={k:errors(v) for k,v in pred.items()},
             paired_unit={k:paired(pred['factorized'],pred[k]) for k in NAMES if k!='factorized'},
             paired_dollar={k:paired_dollars(pred['factorized'],pred[k]) for k in NAMES if k!='factorized'})
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
