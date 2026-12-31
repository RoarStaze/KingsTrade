"""M122: complementary independent flow vectors, no duplicate return inputs."""
import argparse,json
from pathlib import Path
from king_explicit_micro_compare import validate_vector,load_explicit,load_lighter,load_markets,extend
from king_daily_micro_context import qualified_day
from king_paired_walkforward import eligible,days,ts
from king_quote_calibration import checked
from king_debit_cap import FEE,replay
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,quality,diagnostic
from king_debit_attribution import tape,metrics

def combined_vector(explicit,lighter):
    return list(validate_vector(explicit))+list(validate_vector(lighter)[3:])

def run(root,manifest,sha,lighter,prior,prior_sha):
    hl,_=load_explicit(manifest,sha);li=load_lighter(lighter);ref=checked(prior,prior_sha)
    if ref['source_grid_manifest_sha']!=sha:raise ValueError('Prior source mismatch')
    orig,ev=load_markets(root);matched=[p for p in orig if p[1]['close'] in hl and p[1]['close'] in li]
    combined={p[1]['close']:combined_vector(hl[p[1]['close']],li[p[1]['close']]) for p in matched}
    if len(matched)!=ref['matched']:raise ValueError('Prior matched universe differs')
    out=dict(scope='Fixed complementary trade-flow ablation on two-source matched July 240s, earlier-only daily; reused supports no actual fills, independent holdout or orders.',source_grid_manifest_sha=sha,prior_sha=prior_sha,matched=len(matched),daily_coverage={},results={},quality={},diagnostic={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for kind in FEE:
        pred={k:[] for k in ('base','lighter','explicit','combined')};qualified=0
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo);train=[p for p in matched if eligible(p,t)];target=[p for p in matched if t<=p[0]['close']<t+86400]
            ok=qualified_day(len(train),days(train),len(target));out['daily_coverage'][lo]=dict(train=len(train),train_days=days(train),target=len(target),qualified=ok)
            if not ok:continue
            qualified+=1
            for k,f,n in (('base',None,8),('lighter',li,14),('explicit',hl,14),('combined',combined,17)):
                tr=[r for p in train if (r:=extend(p,ev,f,kind))['options']];ta=[extend(p,ev,f,kind) for p in target]
                pred[k].extend(probabilities(ta,fit(tr,n)))
        if out['daily_coverage']!=ref['daily_coverage']:raise ValueError('Prior coverage differs')
        if qualified<7 or len(pred['base'])<500:
            out['results'][kind]=dict(qualification='INSUFFICIENT_MATCHED_COVERAGE');continue
        out['results'][kind]={}
        for k,r in pred.items():
            a=replay(r);m=metrics(tape(r))
            if any(round(m[z],5)!=a[z] for z in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
            v=dict(replay=a,concentration=m,leave_one_day_out=[min(a['pnl']-x for x in a['daily_net'].values()),max(a['pnl']-x for x in a['daily_net'].values())])
            if k!='combined' and json.loads(json.dumps(v))!=ref['results'][kind][k]:raise ValueError('Exact M119 comparator mismatch')
            out['results'][kind][k]=v
        out['quality'][kind]={k:quality(r) for k,r in pred.items()};out['diagnostic'][kind]={k:diagnostic(r) for k,r in pred.items()}
        out['paired'][kind]={k:paired(pred[k],pred['combined']) for k in ('base','lighter','explicit')}
        print(kind,{k:{z:r['replay'][z] for z in ('intents','supported','wins','pnl','spent','drawdown')} for k,r in out['results'][kind].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','source-grid-manifest','lighter-features','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    for k in ('source-grid-manifest-sha256','prior-report-sha256'):p.add_argument('--'+k,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private report required')
    r=run(a.archive_root,a.source_grid_manifest,a.source_grid_manifest_sha256,a.lighter_features,a.prior_report,a.prior_report_sha256)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
