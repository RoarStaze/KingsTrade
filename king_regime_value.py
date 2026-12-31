"""M155: fixed source-conditioned distribution shape as one settlement proxy."""
import argparse,json,math,hashlib
import numpy as np
from pathlib import Path
from datetime import datetime,timezone
from king_quote_calibration import checked
from king_source_sequence import BAR_SHA,load_bars,market_decision_day,eligible_training
from king_source_dispersion import recent_magnitude
from king_source_distribution import source_samples,distribution,empirical
from king_source_regime import regime,shrink
from king_distribution_value import append_proxy,proxy_logits,DIST_SHA,VARIANTS,DIMS
from king_source_ensemble import AUGUST_SHA,AUGUST_REPORT_SHA
from king_explicit_micro_compare import load_explicit
from king_aug_explicit_compare import (august_calendar,load_august,validate_lighter,extend_august,LIGHTER_FEATURE_SHA)
from king_paired_walkforward import ts
from king_aug_micro_context import count_days,eligible_single
from king_daily_micro_context import qualified_day
from king_common_dynamics import fit,paired
from king_debit_cap import FEE,replay
from king_joint_depth import probabilities
from king_reverse_factorization import summarize
REGIME_SHA='79a5d753cfeaa03b6004a4fac4ca9de8ce45c5072bbf08ee6db8b657479eda20'
VALUE_SHA='f85eb968f9d1dd669a70293068e2de319a7003cff4fcb31e8d8c10bfe669ce32'
ALL=VARIANTS+('base_regime','explicit_regime')
ALL_DIMS=DIMS+(9,15)

def regime_logits(gap,pooled,local):
    if not math.isfinite(gap):raise ValueError('Invalid normalized gap')
    q=empirical(pooled,-gap)
    p=1-float(shrink(empirical(local,-gap) if len(local) else q,q,len(local)))
    p=min(.999,max(.001,p));z=math.log(p/(1-p))
    return z,-z

def append_regime(row,pooled,local):
    opts=[]
    for o in row['options']:
        if o['side'] not in ('yes','no') or len(o['x']) not in (8,14):raise ValueError('Invalid proxy row')
        g=o['x'][4] if o['side']=='yes' else -o['x'][4]
        y,n=regime_logits(g,pooled,local)
        opts.append(dict(o,x=[*o['x'],y if o['side']=='yes' else n]))
    return dict(row,options=opts)

def summary(pred):
    return dict(results={k:summarize(r) for k,r in pred.items()},paired={
        a+'_'+b:paired(pred[a],pred[b]) for a,b in (('base_emp','base_regime'),('base','base_regime'),('explicit_emp','explicit_regime'),('explicit','explicit_regime'))})

def run(root,bar_manifest,dist_report,regime_report,prior_value,august_manifest,august_lighter,august_report):
    bars=load_bars(bar_manifest);dist=checked(dist_report,DIST_SHA);reg=checked(regime_report,REGIME_SHA);value=checked(prior_value,VALUE_SHA)
    if not reg['cases']['august480']['source_gate']:raise ValueError('Source regime gate failed')
    h=510;pr=dist['cases']['august480'];rp=reg['cases']['august480']
    starts,z=source_samples(bars,h)
    if len(starts)!=pr['training_candidates']:raise ValueError('Prior source sample mismatch')
    groups=np.array([regime(bars,int(t)) for t in starts],np.int64)
    ax,_=load_explicit(august_manifest,AUGUST_SHA,expected_calendar=august_calendar(),checkpoint_seconds=480)
    al=validate_lighter(checked(august_lighter,LIGHTER_FEATURE_SHA));orig,ev=load_august(root)
    rows=[r for r in orig if r['close'] in ax and r['close'] in al];ar=checked(august_report,AUGUST_REPORT_SHA)
    if len(rows)!=ar['matched'] or len(rows)!=value['original']:raise ValueError('Original cohort mismatch')
    lookup={};rlookup={}
    for r in rows:
        t=int(r['close'])-h;d=market_decision_day(int(r['close']),h);g=regime(bars,t)
        if g is None:continue
        rlookup[int(r['close'])]=g
        if d in lookup:continue
        pooled,n,nd=distribution(starts,z,d,h)
        if pooled is None:lookup[d]=None;continue
        m=eligible_training(starts,h,d);parts={k:np.sort(z[m&(groups==k)]) for k in (0,1)}
        key=datetime.fromtimestamp(d,timezone.utc).date().isoformat();old=pr['coverage'].get(key);oldr=rp['coverage'].get(key)
        if old is not None and old.get('sorted_sha')!=hashlib.sha256(pooled.astype('<f8').tobytes()).hexdigest():raise ValueError('M150 distribution mismatch')
        if oldr is not None and (len(parts[0])!=oldr['train_low'] or len(parts[1])!=oldr['train_high']):raise ValueError('M153 group mismatch')
        lookup[d]=(pooled,parts)
    matched=[r for r in rows if int(r['close']) in rlookup and lookup.get(market_decision_day(int(r['close']),h)) is not None]
    if len(matched)!=value['matched']:raise ValueError('M152 matched subset mismatch')
    fs=dict(base=None,lighter=al,explicit=ax);out=dict(scope='Fixed source regime-distribution proxy on reused historical settlement-value labels, no actual execution or profit claim.',
        bar_sha=BAR_SHA,prior_value_sha=VALUE_SHA,regime_sha=REGIME_SHA,original=len(rows),matched=len(matched),coverage={},results={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        pred={k:[] for k in ALL};cover={}
        for day in august_calendar()[7:]:
            t=ts(day);tr=[r for r in matched if eligible_single(r,t)];ta=[r for r in matched if t<=r['close']<t+86400];ok=qualified_day(len(tr),count_days(tr),len(ta))
            cover[day]=dict(train=len(tr),train_days=count_days(tr),target=len(ta),qualified=ok)
            if not ok:continue
            for k,n in zip(ALL,ALL_DIMS):
                base=k.split('_')[0];ft=fs[base]
                def extend(r):
                    a=extend_august(r,ev,ft,fee);c=int(r['close']);d=market_decision_day(c,h)
                    if '_' not in k:return a
                    pooled,parts=lookup[d]
                    if k.endswith('_regime'):return append_regime(a,pooled,parts[rlookup[c]])
                    return append_proxy(a,pooled,'empirical' if k.endswith('_emp') else 'gaussian')
                train=[r for p in tr if (r:=extend(p))['options']];target=[extend(p) for p in ta]
                pred[k].extend(probabilities(target,fit(train,n)))
        if cover!=value['coverage'][fee]:raise ValueError('M152 day coverage mismatch')
        for k in VARIANTS:
            if json.loads(json.dumps(replay(pred[k])))!=value['results'][fee]['results'][k]['replay']:raise ValueError('M152 original proxy replay mismatch')
        out['coverage'][fee]=cover;out['results'][fee]=summary(pred)
        print(fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in out['results'][fee]['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','bar-manifest','dist-report','regime-report','prior-value','august-manifest','august-lighter','august-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,a.bar_manifest,a.dist_report,a.regime_report,a.prior_value,a.august_manifest,a.august_lighter,a.august_report)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
