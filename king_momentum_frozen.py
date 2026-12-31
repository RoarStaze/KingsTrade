"""M184: frozen February own-contract momentum model into March history."""
import argparse,json
from pathlib import Path
from king_own_momentum_anchor import source,project,describe,NAMES
from king_monotone_price import load
from king_reverse_factorization import market_example,fit_reverse
from king_debit_cap import FEE,resized
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts
from king_market_intercept import fit_intercept
from king_unconditional_anchor import fit_anchor
from king_quote_calibration import checked
PRIOR_SHA='97ae9554bfd8bfe76885cd3bc6afc1b26a2b15d80a3addcf578273712a850c3c'

def frozen_training(rows,cut):
    return [p for p in rows if p['options'] and eligible_single(p,cut)]

def run(root,prior):
    src,_=source(root);rows,ev,_=load(root);matched=[r for r in rows if r['close'] in src]
    out=dict(scope='Frozen historical February to March momentum stress, reused labels, no assumptions of actual fills or independent proof.',prior_sha=PRIOR_SHA,results={},authorizes_orders=False,authorizes_promotion=False,no_trade=dict(trades=0,pnl=0.))
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in matched];cut=ts('2026-03-01')
        tr=frozen_training(r,cut)
        if len(tr)!=prior['blocks']['2026-03-01'][fee].get('train',len(tr)):
            raise ValueError('M183 frozen earlier cohort mismatch')
        if len(tr)<1000 or count_days(tr)<7:raise ValueError('Insufficient earlier training')
        x,y=zip(*(market_example(p,8) for p in tr));b0=fit_intercept([z[0] for z in x],y);m=fit_reverse(tr,8)
        mods={k:fit_anchor([[z[0],src[p['close']][k]] for p,z in zip(tr,x)],y) for k in NAMES[2:]}
        if m is None or any(v is None for v in mods.values()):raise ValueError('Earlier frozen support mismatch')
        _,_,w,l=m;allpred={k:[] for k in NAMES};fc=[];blocks={}
        for lo,hi in (('2026-03-01','2026-03-15'),('2026-03-15','2026-04-01')):
            a,b=ts(lo),ts(hi);ta=[p for p in r if a<=p['close']<b]
            ref=prior['blocks'][lo][fee];expected=ref['accuracy']['raw']['count']
            if sum(bool(p['options']) for p in ta)!=expected:raise ValueError('M183 matched target mismatch')
            pred,f=project(ta,src,b0,mods,w,l)
            z=describe(pred,f)
            if z['accuracy']['raw']!=ref['accuracy']['raw']:raise ValueError('M183 raw forecast comparator mismatch')
            blocks[lo]=z;fc.extend(f)
            for k in NAMES:allpred[k].extend(pred[k])
        q=describe(allpred,fc);out['results'][fee]=dict(training=len(tr),days=count_days(tr),blocks=blocks,overall=q)
        print(fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],q['accuracy'][k]['accuracy']) for k,v in q['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
