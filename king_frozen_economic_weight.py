"""M191: four-minute fixed calendar sensitivity, unchanged economic weights."""
import argparse,json
from pathlib import Path
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts,BLOCKS
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized
from king_reverse_factorization import summarize
from king_conditional_price_band import conditional_scores
from king_economic_weight import NAMES,fit_conditional,errors,paired_dollars
from king_common_dynamics import paired
PRIOR_SHA='ae5539925055944939a8a70c02a70277344482dac4ac520de224fab4a472f2a9'

def blocks():return BLOCKS

def describe(pred):
    return dict(results={k:summarize(v) for k,v in pred.items()},
                conditional_scores={k:conditional_scores(v) for k,v in pred.items()},
                dollar_errors={k:errors(v) for k,v in pred.items()},
                paired_unit={k:paired(pred['factorized'],pred[k]) for k in NAMES if k!='factorized'},
                paired_dollar={k:paired_dollars(pred['factorized'],pred[k]) for k in NAMES if k!='factorized'})

def run(root,prior):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:
        raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Reused historical calendar sensitivity, not independent holdout, live prediction or actual fills.',
             source_sha=SOURCE_SHA,prior_sha=PRIOR_SHA,fees={},no_trade=dict(trades=0,pnl=0.),
             authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        allpred={k:[] for k in NAMES};parts={}
        for lo,hi in blocks():
            a,b=ts(lo),ts(hi);tr0=[x for x in orig if eligible(x,a)];ta0=[x for x in orig if a<=x[0]['close']<b]
            if len(tr0)<500 or days(tr0)<7 or len(ta0)<200 or days(ta0)<4:raise ValueError('Insufficient frozen calendar')
            tr=[resized(x[1],ev[x[1]['close']],fee) for x in tr0];tr=[x for x in tr if x['options']]
            ta=[resized(x[1],ev[x[1]['close']],fee) for x in ta0]
            ref=prior['fees'][fee]['coverage']
            if len(tr)!=ref[lo]['train'] or len(ta)!=sum(v['matched'] for day,v in ref.items() if lo<=day<hi):raise ValueError('M189 coverage mismatch')
            n,s,w=fit_fixed(tr);p={'factorized':probabilities(ta,(n,s,w))}
            for k,power in NAMES.items():
                if k=='factorized':continue
                m,_=fit_conditional(tr,power);p[k]=probabilities(ta,(n,s,m))
            for k in NAMES:allpred[k].extend(p[k])
            block=describe(p);block.update(train=len(tr),matched=len(ta));parts[lo]=block
            print(lo,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in block['results'].items()},flush=True)
        if len(allpred['factorized'])!=prior['fees'][fee]['results']['factorized']['replay']['markets']:raise ValueError('M189 evaluation population mismatch')
        out['fees'][fee]=dict(blocks=parts,continuous=describe(allpred))
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
