"""M145: fixed lower-only earlier-OOF conditional calibration, broad chronology."""
import argparse,json
from pathlib import Path
from king_monotone_price import load,BLOCKS,cond_accuracy
from king_broad_reverse import PRIOR_SHA
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized,replay
from king_paired_calibration import positive_supported,correction,adjusted
from king_reverse_factorization import summarize

def prior_points(rows,t):
    return positive_supported([r for r in rows if eligible_single(r,t)])

def summary(base,corrected):
    return dict(base=dict(summarize(base),supported_direction=cond_accuracy(base)),
                corrected=dict(summarize(corrected),supported_direction=cond_accuracy(corrected)),
                paired=paired(base,corrected))

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('Unexpected archive coverage')
    out=dict(scope='Fixed prior-OOF conditional calibration on reused broad earlier-only historical support proxies; no actual fills or independent evidence.',
        prior_sha=PRIOR_SHA,archive_coverage=cov,blocks={},continuous={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        history=[];base=[];corrected=[];r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);train=[p for p in r if p['options'] and eligible_single(p,a)];target=[p for p in r if a<=p['close']<b]
            orig=prior['blocks'][tag][fee];block=dict(train=len(train),target=len(target))
            out['blocks'].setdefault(tag,{})[fee]=block
            if 'qualification' in orig:block['qualification']='PRIOR_BLOCK_UNQUALIFIED';continue
            if len(train)!=orig['train'] or len(target)!=orig['evaluation_markets'] or count_days(train)!=orig['train_days']:raise ValueError('Prior coverage mismatch')
            raw=probabilities(target,fit(train,8))
            if json.loads(json.dumps(replay(raw)))!=orig['results']['factorized']['replay']:raise ValueError('Exact original replay mismatch')
            pts=prior_points(history,a);nd=len({int(x['close']//86400) for x in pts});shift=correction(pts) if nd>=5 else None
            block.update(prior_positive_supported=len(pts),prior_days=nd,prior_wins=sum(x['won'] for x in pts),shift=shift)
            # Always retain prior raw out-of-fit predictions irrespective of whether calibration was qualified.
            history.extend(raw)
            if shift is None:
                block['qualification']='INSUFFICIENT_PRIOR_CALIBRATION'
                continue
            rescored=adjusted(raw,shift);block.update(summary(raw,rescored));base.extend(raw);corrected.extend(rescored)
            print(tag,fee,len(pts),shift,{k:(block[k]['replay']['supported'],block[k]['replay']['wins'],block[k]['replay']['pnl']) for k in ('base','corrected')},flush=True)
        if base:out['continuous'][fee]=summary(base,corrected)
        else:out['continuous'][fee]=dict(qualification='INSUFFICIENT_PRIOR_CALIBRATION')
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
