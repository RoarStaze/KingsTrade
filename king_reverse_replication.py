"""M130: fixed unchanged reverse-factorization later-calendar replication."""
import argparse,json
from datetime import date,timedelta
from pathlib import Path
from king_frozen_micro_context import TARGETS,load_block,extend,disjoint
from king_aug_micro_context import load as load_aug,eligible_single,count_days
from king_paired_walkforward import ts
from king_daily_micro_context import qualified_day
from king_debit_cap import FEE,replay
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities
from king_reverse_factorization import fit_reverse,predict_reverse,additional_quality,summarize
from king_quote_calibration import checked
INPUT_SHA='219c721203944a807c39d58952fb47c170a6103d3d2c1e5c7779cf64c9abee4b'
PRIOR_SHA='96e1468f9d6a12e13b31fcaf57812207d3ca4af8dc67f2019098a5a94bc4cf65'

def qualify_block(markets,days):return markets>=200 and days>=4
def disjoint_target(a,b):disjoint(a,b)

def run(root,inputs,prior):
    _,_,ev,matched,feat=load_aug(root,*inputs['train']);allrows=list(matched);blocks={}
    for tag,spec in TARGETS.items():
        _,_,e,m,f=load_block(root,*inputs[tag],spec)
        disjoint_target(allrows,m);allrows.extend(m);ev.update(e);feat.update(f);blocks[tag]=m
    allrows.sort(key=lambda r:r['close'])
    out=dict(scope='Fixed unchanged reverse-factorization on later previously studied historical support proxies, no actual fills or independent holdout.',
             input_sha=INPUT_SHA,prior_sha=PRIOR_SHA,blocks={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for kind in FEE:
        for tag,spec in TARGETS.items():
            matched=blocks[tag];block=out['blocks'].setdefault(tag,dict(matched=len(matched),days=count_days(matched),results={}))
            o=dict(coverage={},results={});block['results'][kind]=o
            if not qualify_block(len(matched),count_days(matched)):
                o['qualification']='INSUFFICIENT_MATCHED_COVERAGE';continue
            base={k:[] for k in ('base','external')};rev={k:[] for k in base};orig={k:[] for k in base}
            lo,hi=date.fromisoformat(spec[2]),date.fromisoformat(spec[3])
            for i in range((hi-lo).days):
                day=(lo+timedelta(days=i)).isoformat();t=ts(day)
                tr=[r for r in allrows if eligible_single(r,t)];ta=[r for r in matched if t<=r['close']<t+86400]
                if not qualified_day(len(tr),count_days(tr),len(ta)):continue
                train=[r for p in tr if (r:=extend(p,ev,feat,kind))['options']];target=[extend(p,ev,feat,kind) for p in ta]
                fixed={k:probabilities(target,fit(train,n)) for k,n in (('base',8),('external',14))}
                for k,rs in fixed.items():orig[k].extend(rs)
                models={k:fit_reverse(train,n) for k,n in (('base',8),('external',14))}
                ok=all(m is not None for m in models.values());o['coverage'][day]=dict(train=len(tr),target=len(ta),qualified=ok)
                if not ok:continue
                for k,m in models.items():
                    base[k].extend(fixed[k]);rev[k].extend(predict_reverse(target,m))
            for k,rs in orig.items():
                if json.loads(json.dumps(replay(rs)))!=prior['blocks'][tag]['results'][kind][k]['replay']:raise ValueError('Original M118 comparator mismatch')
            nd=count_days(base['base']);o.update(qualified_days=nd,qualified_markets=len(base['base']))
            if not qualify_block(len(base['base']),nd):
                o['qualification']='INSUFFICIENT_MATCHED_SUPPORT_STATES';continue
            for k,b in base.items():
                r=rev[k];o['results'][k]=dict(factorized=summarize(b),reverse=summarize(r),unconditional=additional_quality(r),paired=paired(b,r))
            print(tag,kind,{k:{z:(v[z]['replay']['supported'],v[z]['replay']['wins'],v[z]['replay']['pnl']) for z in ('factorized','reverse')} for k,v in o['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','input-manifest','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    d=checked(a.input_manifest,INPUT_SHA)
    if set(d)!=set(['train',*TARGETS]):raise ValueError('Unexpected historical blocks')
    args={k:(a.input_manifest.parent/v['manifest'],v['manifest_sha'],a.input_manifest.parent/v['identity'],v['identity_sha']) for k,v in d.items()}
    r=run(a.archive_root,args,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
