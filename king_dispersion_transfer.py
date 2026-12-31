"""M151: fixed source-dispersion frozen July240 to August480 stress."""
import argparse,json
from pathlib import Path
from king_source_sequence import BAR_SHA,load_bars
from king_source_dispersion import recent_magnitude
from king_dispersion_value import add_dispersion,summary,VARIANTS
from king_source_ensemble import AUGUST_SHA,JULY_REPORT_SHA,AUGUST_REPORT_SHA,NAMES
from king_explicit_micro_compare import load_explicit,load_lighter,load_markets,extend
from king_aug_explicit_compare import (august_calendar,load_august,validate_lighter,extend_august,LIGHTER_FEATURE_SHA,JULY_EXPLICIT_SHA)
from king_paired_walkforward import eligible,days,ts
from king_aug_micro_context import count_days
from king_quote_calibration import checked
from king_common_dynamics import fit
from king_joint_depth import probabilities
from king_debit_cap import FEE,replay

def qualified(n,d,m,e):return n>=500 and d>=7 and m>=500 and e>=7

def run(root,bar_manifest,july_manifest,july_lighter,august_manifest,august_lighter,july_report,august_report):
    bars=load_bars(bar_manifest)
    jx,_=load_explicit(july_manifest,JULY_EXPLICIT_SHA);jl=load_lighter(july_lighter);jo,je=load_markets(root)
    j=[r for r in jo if r[1]['close'] in jx and r[1]['close'] in jl]
    ax,_=load_explicit(august_manifest,AUGUST_SHA,expected_calendar=august_calendar(),checkpoint_seconds=480)
    al=validate_lighter(checked(august_lighter,LIGHTER_FEATURE_SHA));ao,ae=load_august(root)
    a=[r for r in ao if r['close'] in ax and r['close'] in al]
    jr=checked(july_report,JULY_REPORT_SHA);ar=checked(august_report,AUGUST_REPORT_SHA)
    if len(j)!=jr['matched'] or len(a)!=ar['matched']:raise ValueError('Original cohort mismatch')
    cut=ts('2026-08-01');jtrain=[r for r in j if eligible(r,cut)]
    if len(jtrain)!=ar['frozen']['july_training'] or days(jtrain)!=ar['frozen']['july_days']:raise ValueError('Original transfer training mismatch')
    jvol={r[1]['close']:recent_magnitude(bars,int(r[1]['close'])-270,270) for r in jtrain}
    avol={r['close']:recent_magnitude(bars,int(r['close'])-510,510) for r in a}
    jm=[r for r in jtrain if jvol[r[1]['close']] is not None];am=[r for r in a if avol[r['close']] is not None]
    out=dict(scope='Frozen historical cross-horizon dispersion stress, reused settlement support proxies, no live or actual execution.',
        source_sha=BAR_SHA,july_original=len(jtrain),july_matched=len(jm),july_days=days(jm),aug_original=len(a),aug_matched=len(am),aug_days=count_days(am),results={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    if not qualified(len(jm),days(jm),len(am),count_days(am)):return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    jf=dict(base=None,lighter=jl,explicit=jx);af=dict(base=None,lighter=al,explicit=ax)
    for fee in FEE:
        for k,n in zip(NAMES,(8,14,14)):
            tr=[r for p in jtrain if (r:=extend(p,je,jf[k],fee))['options']]
            ta=[extend_august(p,ae,af[k],fee) for p in a]
            if json.loads(json.dumps(replay(probabilities(ta,fit(tr,n)))))!=ar['frozen']['results'][fee]['results'][k]['replay']:raise ValueError('Original frozen replay mismatch')
        pred={}
        for k,n in zip(VARIANTS,(8,14,14,10,16)):
            src=k.replace('_disp','')
            def train_row(p):
                r=extend(p,je,jf[src],fee)
                return add_dispersion(r,jvol[p[1]['close']]) if k.endswith('_disp') else r
            def test_row(p):
                r=extend_august(p,ae,af[src],fee)
                return add_dispersion(r,avol[p['close']]) if k.endswith('_disp') else r
            tr=[r for p in jm if (r:=train_row(p))['options']];ta=[test_row(p) for p in am]
            pred[k]=probabilities(ta,fit(tr,n))
        out['results'][fee]=summary(pred)
        print(fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in out['results'][fee]['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','bar-manifest','july-manifest','july-lighter','august-manifest','august-lighter','july-report','august-report','output'):
        p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private report required')
    r=run(a.archive_root,a.bar_manifest,a.july_manifest,a.july_lighter,a.august_manifest,a.august_lighter,a.july_report,a.august_report)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
