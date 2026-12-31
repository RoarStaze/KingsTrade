"""M113: earlier out-of-fit conditional calibration of daily independent trade context."""
import argparse,json
from pathlib import Path
from king_daily_micro_context import load,qualified_day
from king_daily_calibration import prior_points,day_offset
from king_paired_calibration import adjusted
from king_paired_walkforward import eligible,days,ts
from king_debit_cap import FEE,resized,replay
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,quality,diagnostic
from king_debit_attribution import tape,metrics
from king_quote_calibration import checked
M109_SHA='be58a23fd49c6a8f82672f481b3961dc485bd13f28ee98e86f49e66b2e7c800a'

def apply_context(pred):
    if set(pred)!=set(('base','external')) or [r['close'] for r in pred['base']]!=[r['close'] for r in pred['external']]:raise ValueError('Unmatched forecast calendar')
    coverage={};scored={k:[] for k in ('base','external','base_corrected','external_corrected')}
    for day in range(8,21):
        lo=f'2026-07-{day:02d}';t=ts(lo)
        pts={k:prior_points(r,t) for k,r in pred.items()}
        shifts={k:day_offset(p) for k,p in pts.items()}
        current={k:[r for r in rr if t<=r['close']<t+86400] for k,rr in pred.items()}
        ok=bool(current['base']) and all(s is not None for s in shifts.values())
        coverage[lo]=dict(matched=len(current['base']),correction_support={k:len(p) for k,p in pts.items()},shifts=shifts,qualified=ok)
        if not ok:continue
        for k in ('base','external'):
            scored[k].extend(current[k]);scored[k+'_corrected'].extend(adjusted(current[k],shifts[k]))
    return coverage,scored

def run(root,manifest,identity,prior_report):
    ref=checked(prior_report,M109_SHA)
    ms,ids,included,orig,ev,matched,features=load(root,manifest,identity)
    out=dict(scope='Fixed earlier OOF nonpositive conditional correction of daily microstructure estimates, reused July; no actual fills, independent holdout or orders.',source_sha=ms,identity_sha=ids,matched=len(matched),coverage={},results={},quality={},diagnostic={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for kind in FEE:
        def extend(p):
            a=resized(p[1],ev[p[1]['close']],kind)
            a['options']=[dict(o,x=o['x']+[z*(1 if o['side']=='yes' else -1) for z in features[a['close']]]) for o in a['options']]
            return a
        pred={k:[] for k in ('base','external')}
        for day in range(8,21):
            t=ts(f'2026-07-{day:02d}');training=[p for p in matched if eligible(p,t)];target=[p for p in matched if t<=p[0]['close']<t+86400]
            if not qualified_day(len(training),days(training),len(target)):continue
            tr=[r for p in training if (r:=extend(p))['options']];ta=[extend(p) for p in target]
            for k,n in (('base',8),('external',14)):pred[k].extend(probabilities(ta,fit(tr,n)))
        for k,r in pred.items():
            if json.loads(json.dumps(replay(r)))!=ref['results'][kind][k]['replay']:raise ValueError('M109 baseline mismatch')
        cov,scored=apply_context(pred);out['coverage'][kind]=cov
        if not scored['base']:
            out['results'][kind]=dict(qualification='INSUFFICIENT_PRIOR_CALIBRATION');continue
        out['results'][kind]={}
        for k,r in scored.items():
            a=replay(r);m=metrics(tape(r))
            if any(round(m[q],5)!=a[q] for q in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
            out['results'][kind][k]=dict(replay=a,concentration=m,leave_one_day_out=[min(a['pnl']-v for v in a['daily_net'].values()),max(a['pnl']-v for v in a['daily_net'].values())])
        out['quality'][kind]={k:quality(r) for k,r in scored.items()};out['diagnostic'][kind]={k:diagnostic(r) for k,r in scored.items()};out['paired'][kind]={k:paired(scored[k],scored[k+'_corrected']) for k in ('base','external')}
        print(kind,{k:{q:r['replay'][q] for q in ('intents','supported','wins','pnl','spent','drawdown')} for k,r in out['results'][kind].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','manifest','identity','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external output required')
    r=run(a.archive_root,a.manifest,a.identity,a.prior_report)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
