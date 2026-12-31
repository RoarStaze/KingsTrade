"""M180: unchanged USD support-replay fee and forecast-value attribution."""
import argparse,json
from pathlib import Path
from king_usd_supported_anchor import source_map,BLOCKS
from king_monotone_price import load
from king_usd_disagreement_anchor import features,predict,NAMES,exact
from king_reverse_factorization import market_example,fit_reverse
from king_market_intercept import fit_intercept
from king_unconditional_anchor import fit_anchor
from king_debit_cap import FEE,resized,replay
from king_aug_micro_context import eligible_single
from king_paired_walkforward import ts
from king_quote_calibration import checked
from king_broad_fee_attribution import describe
PRIOR_SHA='d234ab4a7c38612b7df593a6a7a67812a4a667e054e48b187d6d28ec5e386314'

def run(root,prior):
    rows,ev,_=load(root);src,_=source_map(root)
    eligible=[r for r in rows if r['close'] in src]
    out=dict(scope='Fixed historical USD-supported economic fee and forecast attribution, not actual fills or alternative strategy.',prior_sha=PRIOR_SHA,blocks={},continuous={},authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in eligible];allpred={k:[] for k in NAMES};fc=[]
        for lo,hi in BLOCKS:
            if lo not in prior['blocks'] or fee not in prior['blocks'][lo]:continue
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b]
            xy=[market_example(r,8) for r in tr];x=[z for z,_ in xy];y=[v for _,v in xy];b0=fit_intercept([z[0] for z in x],y);s=fit_reverse(tr,8)
            mods={k:fit_anchor([features(z,*src[p['close']],k) for p,z in zip(tr,x)],y) for k in ('usd_anchor','usdt_residual','usd_residual')}
            if s is None or any(v is None for v in mods.values()):raise ValueError('M177 earlier fit mismatch')
            _,_,w,l=s;pred,f=predict(ta,src,b0,mods,w,l);ref=prior['blocks'][lo][fee];exact(pred,f,ref)
            result={k:describe(v,ref['results'][k]) for k,v in pred.items()}
            out['blocks'].setdefault(lo,{})[fee]=result
            for k in NAMES:allpred[k].extend(pred[k])
            fc.extend(f)
        if fc:
            ref=prior['continuous'][fee];exact(allpred,fc,ref)
            out['continuous'][fee]={k:describe(v,ref['results'][k]) for k,v in allpred.items()}
            print(fee,{k:{n:round(v['aggregate'][n],5) for n in ('gross_before_fees','fees_and_rounding','net','win_effect','support_effect')} for k,v in out['continuous'][fee].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
