"""M149: fixed causal rolling source-dispersion context for settlement-value research."""
import argparse,json,math
from pathlib import Path
from king_source_sequence import BAR_SHA,load_bars
from king_source_dispersion import recent_magnitude
from king_source_ensemble import AUGUST_SHA,JULY_REPORT_SHA,AUGUST_REPORT_SHA,NAMES,daily
from king_explicit_micro_compare import load_explicit,load_lighter,load_markets,extend,calendar
from king_aug_explicit_compare import (august_calendar,load_august,validate_lighter,extend_august,LIGHTER_FEATURE_SHA,JULY_EXPLICIT_SHA)
from king_paired_walkforward import eligible,days,ts
from king_aug_micro_context import count_days,eligible_single
from king_daily_micro_context import qualified_day
from king_quote_calibration import checked
from king_common_dynamics import fit,paired
from king_debit_cap import FEE,replay
from king_joint_depth import probabilities
from king_reverse_factorization import summarize
PRIOR_DISPERSION_SHA='1d02b38adbf04e0e300fa8d26aa42795b671ddaae620c1e1d6d87806abdaf020'
VARIANTS=('base','lighter','explicit','base_disp','explicit_disp')

def add_dispersion(row,mag):
    if not math.isfinite(mag) or mag<0:raise ValueError('Invalid causal dispersion')
    v=math.log1p(10000*mag);options=[]
    for o in row['options']:
        if len(o['x']) not in (8,14) or not math.isfinite(o['x'][4]):raise ValueError('Invalid original gap')
        options.append(dict(o,x=[*o['x'],v,o['x'][4]*v]))
    return dict(row,options=options)

def summary(p):
    return dict(results={k:summarize(v) for k,v in p.items()},paired={
        a+'_'+b:paired(p[a],p[b]) for a,b in (('base','base_disp'),('explicit','explicit_disp'),('base','explicit_disp'))})

def run(root,bar_manifest,prior_disp,july_manifest,july_lighter,august_manifest,august_lighter,july_report,august_report):
    bars=load_bars(bar_manifest);disp=checked(prior_disp,PRIOR_DISPERSION_SHA)
    for case in ('july240','august480'):
        v=disp['cases'][case]['overall']
        if not all(v['recent'][k]<v['ridge'][k] and v['recent'][k]<v['mean'][k] for k in ('mae_bps','gaussian_nll')):
            raise ValueError('Unverified motivator for fixed recent dispersion')
    jx,_=load_explicit(july_manifest,JULY_EXPLICIT_SHA);jl=load_lighter(july_lighter);jo,je=load_markets(root)
    j=[r for r in jo if r[1]['close'] in jx and r[1]['close'] in jl]
    ax,_=load_explicit(august_manifest,AUGUST_SHA,expected_calendar=august_calendar(),checkpoint_seconds=480)
    al=validate_lighter(checked(august_lighter,LIGHTER_FEATURE_SHA));ao,ae=load_august(root)
    a=[r for r in ao if r['close'] in ax and r['close'] in al]
    jr=checked(july_report,JULY_REPORT_SHA);ar=checked(august_report,AUGUST_REPORT_SHA)
    if len(j)!=jr['matched'] or len(a)!=ar['matched']:raise ValueError('Unexpected original cohort')
    out=dict(scope='Causal source recent dispersion context on reused historical support proxies; no settlement equivalence or actual execution.',bar_sha=BAR_SHA,source_dispersion_report_sha=PRIOR_DISPERSION_SHA,
        july_report_sha=JULY_REPORT_SHA,august_report_sha=AUGUST_REPORT_SHA,cases={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for tag,rows,ev,fs,ex,cal,close,elig,dc,h,prior in (
        ('july',j,je,dict(base=None,lighter=jl,explicit=jx),extend,calendar(),lambda r:r[1]['close'],eligible,days,270,jr),
        ('august',a,ae,dict(base=None,lighter=al,explicit=ax),extend_august,august_calendar(),lambda r:r['close'],eligible_single,count_days,510,ar)):
        vols={close(r):recent_magnitude(bars,int(close(r))-h,h) for r in rows}
        matched=[r for r in rows if vols[close(r)] is not None];case=dict(original=len(rows),matched=len(matched),coverage={},results={});out['cases'][tag]=case
        for fee in FEE:
            full,cov=daily(rows,ev,fs,ex,cal,close,elig,dc,fee)
            baseline=prior['results'][fee] if tag=='july' else prior['daily'][fee]['results']
            if cov!=prior['daily_coverage']:raise ValueError('Original coverage mismatch')
            for k,p in full.items():
                if json.loads(json.dumps(replay(p)))!=baseline[k]['replay']:raise ValueError('Original replay mismatch')
            pred={k:[] for k in VARIANTS};cover={}
            for day in cal[7:]:
                t=ts(day);tr=[p for p in matched if elig(p,t)];ta=[p for p in matched if t<=close(p)<t+86400];ok=qualified_day(len(tr),dc(tr),len(ta))
                cover[day]=dict(train=len(tr),train_days=dc(tr),target=len(ta),qualified=ok)
                if not ok:continue
                for k,n in zip(VARIANTS,(8,14,14,10,16)):
                    src=k.replace('_disp','');ft=fs[src]
                    def row(p):
                        r=ex(p,ev,ft,fee)
                        return add_dispersion(r,vols[close(p)]) if k.endswith('_disp') else r
                    train=[r for p in tr if (r:=row(p))['options']];target=[row(p) for p in ta]
                    pred[k].extend(probabilities(target,fit(train,n)))
            case['coverage'][fee]=cover
            if sum(r['qualified'] for r in cover.values())<7 or len(pred['base'])<500:
                case['results'][fee]=dict(qualification='INSUFFICIENT_MATCHED_COVERAGE');continue
            case['results'][fee]=summary(pred)
            print(tag,fee,len(pred['base']),{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in case['results'][fee]['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','bar-manifest','prior-dispersion','july-manifest','july-lighter','august-manifest','august-lighter','july-report','august-report','output'):
        p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,a.bar_manifest,a.prior_dispersion,a.july_manifest,a.july_lighter,a.august_manifest,a.august_lighter,a.july_report,a.august_report)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
