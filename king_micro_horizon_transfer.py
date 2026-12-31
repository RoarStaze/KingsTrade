"""M115: frozen July four-minute independent feature recipe to August eight-minute calendar."""
import argparse,json,hashlib
from pathlib import Path
from king_daily_micro_context import load as july_load
from king_aug_micro_context import load as aug_load,count_days
from king_paired_walkforward import eligible,ts
from king_debit_cap import FEE,resized,replay
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,quality,diagnostic
from king_debit_attribution import tape,metrics

def qualified_set(rows):
    return len(rows)>=500 and count_days(rows)>=7

def extend(r,ev,feat,kind):
    a=resized(r,ev[r['close']],kind)
    a['options']=[dict(o,x=o['x']+[z*(1 if o['side']=='yes' else -1) for z in feat[a['close']]]) for o in a['options']]
    return a

def run(root,july_manifest,july_identity,aug_manifest,aug_sha,aug_identity,aug_identity_sha):
    ms,ids,ji,jo,je,jm,jf=july_load(root,july_manifest,july_identity)
    cutoff=ts('2026-08-01')
    train=[p[1] for p in jm if eligible(p,cutoff)]
    ai,ao,ae,am,af=aug_load(root,aug_manifest,aug_sha,aug_identity,aug_identity_sha)
    if {r['close'] for r in train}&{r['close'] for r in am}:raise ValueError('Overlapping market')
    out=dict(scope='Frozen July 240 to August 480 historical source-recipe transfer; reused settlement outcomes, not actual fills, independent holdout or orders.',july_sha=ms,july_identity=ids,aug_sha=aug_sha,aug_identity=aug_identity_sha,train=len(train),train_days=count_days(train),target=len(am),target_days=count_days(am),results={},quality={},diagnostic={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    if not qualified_set(train) or not qualified_set(am):return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    for kind in FEE:
        tr=[a for r in train if (a:=extend(r,je,jf,kind))['options']]
        target=[extend(r,ae,af,kind) for r in am]
        pred={k:probabilities(target,fit(tr,n)) for k,n in (('base',8),('external',14))}
        out['results'][kind]={}
        for k,r in pred.items():
            a=replay(r);m=metrics(tape(r))
            if any(round(m[q],5)!=a[q] for q in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
            out['results'][kind][k]=dict(replay=a,concentration=m,leave_one_day_out=[min(a['pnl']-v for v in a['daily_net'].values()),max(a['pnl']-v for v in a['daily_net'].values())])
        out['quality'][kind]={k:quality(r) for k,r in pred.items()};out['diagnostic'][kind]={k:diagnostic(r) for k,r in pred.items()};out['paired'][kind]=paired(pred['base'],pred['external'])
        print(kind,{k:{q:r['replay'][q] for q in ('intents','supported','wins','pnl','spent','drawdown')} for k,r in out['results'][kind].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','july-manifest','july-identity','aug-manifest','aug-identity','output'):p.add_argument('--'+k,required=True,type=Path)
    for k in ('aug-sha256','aug-identity-sha256'):p.add_argument('--'+k,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external output required')
    r=run(a.archive_root,a.july_manifest,a.july_identity,a.aug_manifest,a.aug_sha256,a.aug_identity,a.aug_identity_sha256)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
