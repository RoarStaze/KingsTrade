"""M118: causal expanding later-calendar daily adaptation against frozen August models."""
import argparse,json
from datetime import date,timedelta
from pathlib import Path
from king_frozen_micro_context import TARGETS,load_block,extend,disjoint
from king_aug_micro_context import load as load_aug,eligible_single,count_days
from king_paired_walkforward import ts
from king_common_dynamics import fit,paired
from king_debit_cap import FEE,replay
from king_joint_depth import probabilities,quality,diagnostic
from king_debit_attribution import tape,metrics
from king_quote_calibration import checked

def earlier_rows(rows,t):return [r for r in rows if eligible_single(r,t)]

def summarize(rows):
    a=replay(rows);m=metrics(tape(rows))
    if any(round(m[q],5)!=a[q] for q in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
    return dict(replay=a,concentration=m,leave_one_day_out=[min(a['pnl']-v for v in a['daily_net'].values()),max(a['pnl']-v for v in a['daily_net'].values())])

def run(root,inputs,prior):
    _,orig,ev,matched,feat=load_aug(root,*inputs['train'])
    frozen=earlier_rows(matched,ts('2026-08-23'));all_rows=list(matched)
    blocks={}
    for tag,spec in TARGETS.items():
        inc,o,e,m,f=load_block(root,*inputs[tag],spec)
        disjoint(all_rows,m);all_rows.extend(m);ev.update(e);feat.update(f)
        blocks[tag]=m
    all_rows.sort(key=lambda r:r['close'])
    out=dict(scope='Fixed expanding daily later-calendar 480s source adaptation against frozen August, reused historical support proxies; no actual fills, orders or independent holdout.',coverage={},blocks={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for kind in FEE:
        ftr=[r for p in frozen if (r:=extend(p,ev,feat,kind))['options']]
        mods={k:fit(ftr,n) for k,n in (('base',8),('external',14))}
        for tag,spec in TARGETS.items():
            matched=blocks[tag];o=out['blocks'].setdefault(tag,dict(matched=len(matched),days=count_days(matched),results={},quality={},diagnostic={},paired={}))
            if len(matched)<200 or count_days(matched)<4:
                o['qualification']='INSUFFICIENT_MATCHED_COVERAGE';continue
            ta=[extend(r,ev,feat,kind) for r in matched]
            frozen_pred={k:probabilities(ta,m) for k,m in mods.items()}
            for k,r in frozen_pred.items():
                if json.loads(json.dumps(summarize(r)))!=prior['blocks'][tag]['results'][kind][k]:raise ValueError('M112 frozen comparator mismatch')
            pred={k:[] for k in ('base','external')}
            lo,hi=date.fromisoformat(spec[2]),date.fromisoformat(spec[3])
            for step in range((hi-lo).days):
                day=(lo+timedelta(days=step)).isoformat();t=ts(day);train=earlier_rows(all_rows,t);target=[p for p in matched if t<=p['close']<t+86400]
                ok=len(train)>=500 and count_days(train)>=7 and bool(target)
                out['coverage'][day]=dict(train=len(train),train_days=count_days(train),target=len(target),qualified=ok)
                if not ok:continue
                tr=[r for p in train if (r:=extend(p,ev,feat,kind))['options']];ta=[extend(p,ev,feat,kind) for p in target]
                for k,n in (('base',8),('external',14)):pred[k].extend(probabilities(ta,fit(tr,n)))
            if any([r['close'] for r in pred[k]]!=[r['close'] for r in frozen_pred[k]] for k in pred):raise ValueError('Daily and frozen comparator target coverage differs')
            o['results'][kind]={k:summarize(r) for k,r in pred.items()}
            o['quality'][kind]={k:quality(r) for k,r in pred.items()};o['diagnostic'][kind]={k:diagnostic(r) for k,r in pred.items()}
            o['paired'][kind]={k:paired(frozen_pred[k],r) for k,r in pred.items()}
            print(kind,tag,{k:{q:r['replay'][q] for q in ('intents','supported','wins','pnl','spent','drawdown')} for k,r in o['results'][kind].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','input-manifest','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    for k in ('input-manifest-sha256','prior-report-sha256'):p.add_argument('--'+k,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    d=checked(a.input_manifest,a.input_manifest_sha256);prior=checked(a.prior_report,a.prior_report_sha256)
    if set(d)!=set(['train',*TARGETS]):raise ValueError('Unexpected blocks')
    args={k:(a.input_manifest.parent/v['manifest'],v['manifest_sha'],a.input_manifest.parent/v['identity'],v['identity_sha']) for k,v in d.items()}
    r=run(a.archive_root,args,prior)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
