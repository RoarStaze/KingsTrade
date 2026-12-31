"""M128: matched economic research of one causal opening-relative source feature."""
import argparse,json,math
from pathlib import Path
from king_explicit_micro_compare import calendar,times,load_explicit,load_lighter,load_markets,extend
from king_aug_explicit_compare import (august_calendar,load_august,validate_lighter,extend_august,LIGHTER_FEATURE_SHA,JULY_EXPLICIT_SHA)
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts,eligible,days
from king_quote_calibration import checked
from king_daily_micro_context import qualified_day
from king_debit_cap import FEE,replay
from king_debit_attribution import tape,metrics
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,quality,diagnostic

def validate_reference(d,sha,checkpoint,cal):
    expected=dict(source_grid_manifest_sha=sha,checkpoint_seconds=checkpoint,opening_seconds=900,lag_seconds=17,window_samples=12,window_step_seconds=5,max_age_seconds=10,source_clock='block_time proxy not receipt')
    if any(d[k]!=v for k,v in expected.items()) or list(d['cover'])!=list(cal):raise ValueError('Unexpected source identity, clock or calendar')
    clocks=set().union(*(times(day) for day in cal));out={}
    for k,x in d['features'].items():
        t=float(k)
        if t not in clocks or t in out or type(x) not in (int,float) or not math.isfinite(x):raise ValueError('Invalid reference value')
        out[t]=float(x)
    for day,r in d['cover'].items():
        if not 0<=r['projected_hours']<=25 or r['valid_taker_rows']<0 or r['reference_closes']!=len(set(out)&times(day)):
            raise ValueError('Reference coverage discrepancy')
    return out

def add_reference(r,f):
    if not math.isfinite(f) or any(len(o['x'])!=14 or o['side'] not in ('yes','no') for o in r['options']):raise ValueError('Invalid opening augmentation')
    return dict(r,options=[dict(o,x=o['x']+[f*(1 if o['side']=='yes' else -1)]) for o in r['options']])

def compare(r):
    out={}
    for k,rows in r.items():
        a=replay(rows);m=metrics(tape(rows))
        if any(round(m[q],5)!=a[q] for q in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
        out[k]=dict(replay=a,concentration=m,leave_one_day_out=[min(a['pnl']-v for v in a['daily_net'].values()),max(a['pnl']-v for v in a['daily_net'].values())])
    return dict(results=out,quality={k:quality(x) for k,x in r.items()},diagnostic={k:diagnostic(x) for k,x in r.items()},
                paired={a+'_'+b:paired(r[a],r[b]) for a,b in (('base','explicit'),('explicit','opening'),('base','opening'))})

def run(root,manifest,sha,lighter,reference,refsha,checkpoint):
    if checkpoint==240:
        if sha!=JULY_EXPLICIT_SHA:raise ValueError('Unexpected July source')
        cal=calendar();light=load_lighter(lighter);orig,ev=load_markets(root)
        close=lambda r:r[1]['close'];ready=eligible;day_count=days;expand=extend
    elif checkpoint==480:
        cal=august_calendar();light=validate_lighter(checked(lighter,LIGHTER_FEATURE_SHA));orig,ev=load_august(root)
        close=lambda r:r['close'];ready=eligible_single;day_count=count_days;expand=extend_august
    else:raise ValueError('Unexpected horizon')
    explicit,cov=load_explicit(manifest,sha,expected_calendar=cal,checkpoint_seconds=checkpoint)
    ref=validate_reference(checked(reference,refsha),sha,checkpoint,cal)
    base=[r for r in orig if close(r) in explicit and close(r) in light]
    matched=[r for r in base if close(r) in ref]
    out=dict(scope='Causal explicit-symbol opening-relative price feature on reused historical support proxies; not BRTI, actual fills or independent holdout.',
             checkpoint_seconds=checkpoint,source_grid_manifest_sha=sha,reference_sha=refsha,prior_matched=len(base),matched=len(matched),daily_coverage={},results={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    folds=[]
    for day in cal[7:]:
        t=ts(day);tr=[r for r in matched if ready(r,t)];ta=[r for r in matched if t<=close(r)<t+86400]
        ok=qualified_day(len(tr),day_count(tr),len(ta));out['daily_coverage'][day]=dict(train=len(tr),train_days=day_count(tr),target=len(ta),qualified=ok)
        if ok:folds.append((tr,ta))
    for kind in FEE:
        pred={k:[] for k in ('base','explicit','opening')}
        def x(p,k):
            r=expand(p,ev,explicit if k!='base' else None,kind)
            return add_reference(r,ref[close(p)]) if k=='opening' else r
        for train,target in folds:
            for k,n in (('base',8),('explicit',14),('opening',15)):
                tr=[r for p in train if (r:=x(p,k))['options']];ta=[x(p,k) for p in target]
                pred[k].extend(probabilities(ta,fit(tr,n)))
        if len(folds)<7 or len(pred['base'])<500:
            out['results'][kind]=dict(qualification='INSUFFICIENT_MATCHED_COVERAGE',days=len(folds),markets=len(pred['base']))
            continue
        out['results'][kind]=compare(pred)
        print(checkpoint,kind,{k:{q:v['replay'][q] for q in ('intents','supported','wins','pnl','spent','drawdown')} for k,v in out['results'][kind]['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','source-grid-manifest','lighter-features','opening-reference','output'):
        p.add_argument('--'+k,required=True,type=Path)
    p.add_argument('--source-grid-manifest-sha256',required=True);p.add_argument('--opening-reference-sha256',required=True)
    p.add_argument('--checkpoint',required=True,type=int,choices=(240,480))
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,a.source_grid_manifest,a.source_grid_manifest_sha256,a.lighter_features,a.opening_reference,a.opening_reference_sha256,a.checkpoint)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
