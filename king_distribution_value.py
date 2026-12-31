"""M152: prior empirical standardized displacement shape as a settlement proxy feature."""
import argparse,json,math,hashlib
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.special import ndtr
from king_source_sequence import BAR_SHA,load_bars,market_decision_day
from king_source_dispersion import recent_magnitude
from king_source_distribution import source_samples,distribution,empirical
from king_source_ensemble import AUGUST_SHA,AUGUST_REPORT_SHA,daily
from king_explicit_micro_compare import load_explicit
from king_aug_explicit_compare import (august_calendar,load_august,validate_lighter,extend_august,LIGHTER_FEATURE_SHA)
from king_paired_walkforward import ts
from king_aug_micro_context import count_days,eligible_single
from king_daily_micro_context import qualified_day
from king_quote_calibration import checked
from king_common_dynamics import fit,paired
from king_debit_cap import FEE,replay
from king_joint_depth import probabilities
from king_reverse_factorization import summarize

DIST_SHA='738a954d72c35011647f57d9fd4c22446be0021c61d6df11b42fa774a769f8d3'
VARIANTS=('base','lighter','explicit','base_gauss','base_emp','explicit_gauss','explicit_emp')
DIMS=(8,14,14,9,9,15,15)

def proxy_logits(gap,samples,mode):
    if not math.isfinite(gap):raise ValueError('Invalid normalized gap')
    if mode=='gaussian':p=float(ndtr(gap))
    elif mode=='empirical':p=float(1-empirical(samples,-gap))
    else:raise ValueError('Unknown proxy')
    p=min(.999,max(.001,p));z=math.log(p/(1-p))
    return z,-z

def append_proxy(row,samples,mode):
    opts=[]
    for o in row['options']:
        if o['side'] not in ('yes','no') or len(o['x']) not in (8,14):raise ValueError('Invalid source row')
        yes=o['x'][4] if o['side']=='yes' else -o['x'][4]
        a,b=proxy_logits(yes,samples,mode)
        opts.append(dict(o,x=[*o['x'],a if o['side']=='yes' else b]))
    return dict(row,options=opts)

def summary(pred):
    pairs=(('base','base_gauss'),('base','base_emp'),('base_gauss','base_emp'),('explicit','explicit_gauss'),('explicit','explicit_emp'),('explicit_gauss','explicit_emp'))
    return dict(results={k:summarize(r) for k,r in pred.items()},paired={a+'_'+b:paired(pred[a],pred[b]) for a,b in pairs})

def run(root,bar_manifest,dist_report,august_manifest,august_lighter,august_report):
    bars=load_bars(bar_manifest);dist=checked(dist_report,DIST_SHA)
    if not dist['cases']['august480']['source_gate']:raise ValueError('Source distribution did not pass')
    h=510;prior=dist['cases']['august480'];starts,z=source_samples(bars,h)
    if len(starts)!=prior['training_candidates']:raise ValueError('Original distribution training universe mismatch')
    ax,_=load_explicit(august_manifest,AUGUST_SHA,expected_calendar=august_calendar(),checkpoint_seconds=480)
    al=validate_lighter(checked(august_lighter,LIGHTER_FEATURE_SHA));orig,ev=load_august(root)
    rows=[r for r in orig if r['close'] in ax and r['close'] in al];ar=checked(august_report,AUGUST_REPORT_SHA)
    if len(rows)!=ar['matched']:raise ValueError('Original August intersection changed')
    lookup={};cov={}
    for r in rows:
        close=int(r['close']);t=close-h;d=market_decision_day(close,h)
        if recent_magnitude(bars,t,h) is None:continue
        if d not in lookup:
            a,n,nd=distribution(starts,z,d,h);lookup[d]=a
            from datetime import datetime,timezone
            k=datetime.fromtimestamp(d,timezone.utc).date().isoformat()
            record=dict(train=n,earlier_days=nd,qualified=a is not None)
            if a is not None:
                record['sorted_sha']=hashlib.sha256(a.astype('<f8').tobytes()).hexdigest()
                old=prior['coverage'].get(k)
                if old is not None and old.get('sorted_sha')!=record['sorted_sha']:raise ValueError('Original distribution mismatch')
            cov[k]=record
    matched=[r for r in rows if recent_magnitude(bars,int(r['close'])-h,h) is not None and lookup.get(market_decision_day(int(r['close']),h)) is not None]
    fs=dict(base=None,lighter=al,explicit=ax);out=dict(scope='Empirical source distribution proxy as settlement-value feature; not official reference or actual fills.',
        bar_sha=BAR_SHA,dist_sha=DIST_SHA,original=len(rows),matched=len(matched),distribution_coverage=cov,coverage={},results={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        full,c=daily(rows,ev,fs,extend_august,august_calendar(),lambda r:r['close'],eligible_single,count_days,fee)
        if c!=ar['daily_coverage']:raise ValueError('Original daily coverage mismatch')
        for k,p in full.items():
            if json.loads(json.dumps(replay(p)))!=ar['daily'][fee]['results'][k]['replay']:raise ValueError('Original baseline mismatch')
        pred={k:[] for k in VARIANTS};cover={}
        for day in august_calendar()[7:]:
            t=ts(day);tr=[r for r in matched if eligible_single(r,t)];ta=[r for r in matched if t<=r['close']<t+86400];ok=qualified_day(len(tr),count_days(tr),len(ta))
            cover[day]=dict(train=len(tr),train_days=count_days(tr),target=len(ta),qualified=ok)
            if not ok:continue
            for k,n in zip(VARIANTS,DIMS):
                base=k.split('_')[0];ft=fs[base]
                def extend(r):
                    a=extend_august(r,ev,ft,fee)
                    return append_proxy(a,lookup[market_decision_day(int(r['close']),h)],'empirical' if k.endswith('_emp') else 'gaussian') if '_' in k else a
                train=[r for p in tr if (r:=extend(p))['options']];target=[extend(p) for p in ta]
                pred[k].extend(probabilities(target,fit(train,n)))
        out['coverage'][fee]=cover
        if sum(v['qualified'] for v in cover.values())<7 or len(pred['base'])<500:
            out['results'][fee]=dict(qualification='INSUFFICIENT_MATCHED_COVERAGE');continue
        out['results'][fee]=summary(pred)
        print(fee,len(pred['base']),{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in out['results'][fee]['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','bar-manifest','dist-report','august-manifest','august-lighter','august-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,a.bar_manifest,a.dist_report,a.august_manifest,a.august_lighter,a.august_report)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
