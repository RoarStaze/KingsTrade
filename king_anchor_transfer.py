"""M157: frozen cross-calendar market-offset settlement stress."""
import argparse,json
from pathlib import Path
from king_unconditional_anchor import (fit_anchor,model_features,predict_model,MODES)
from king_source_sequence import BAR_SHA,load_bars
from king_source_dispersion import recent_magnitude
from king_source_ensemble import AUGUST_SHA
from king_dispersion_value import add_dispersion
from king_explicit_micro_compare import load_explicit,load_lighter,load_markets,extend
from king_aug_explicit_compare import (august_calendar,load_august,validate_lighter,extend_august,LIGHTER_FEATURE_SHA,JULY_EXPLICIT_SHA)
from king_paired_walkforward import eligible,days,ts
from king_aug_micro_context import count_days
from king_quote_calibration import checked
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities
from king_debit_cap import FEE,replay
from king_reverse_factorization import fit_reverse,summarize
from king_source_direction import scores
from king_dispersion_transfer import qualified
PRIOR_SHA='b1d991b073d1777bc1622a4a286d69b2ad36fa82c9f3c9ac4450aabf00d6a092'

def case(bt,ba,et,ea,jvol,avol,prior):
    fd=[add_dispersion(r,jvol[r['close']]) for r in et]
    fa=[add_dispersion(r,avol[r['close']]) for r in ea]
    controls=dict(base=probabilities(ba,fit(bt,8)),explicit_disp=probabilities(fa,fit(fd,16)))
    for k,v in controls.items():
        if json.loads(json.dumps(replay(v)))!=prior[k]['replay']:raise ValueError('M151 matched control mismatch: '+k)
    reverse=fit_reverse(bt,8)
    models={}
    for k,r,n,disp in (('common',bt,8,False),('common_disp',bt,8,True),('anchor_explicit_disp',et,14,True)):
        ex=[model_features(z,n,jvol[z['close']],disp) for z in r]
        xs,ys=zip(*ex);models[k]=fit_anchor(xs,ys)
    if reverse is None or any(m is None for m in models.values()):
        return dict(qualification='INSUFFICIENT_TRAINING_STATES')
    _,_,w,l=reverse
    pred=dict(controls);acc={}
    for k,r,n,disp in (('raw',ba,8,False),('common',ba,8,False),('common_disp',ba,8,True),('anchor_explicit_disp',ea,14,True)):
        pred[k],acc[k]=predict_model(r,ba,n,avol,models.get(k),disp,w,l)
    labels=[(r['close'],r['yes']) for r in acc['raw']]
    if any([(r['close'],r['yes']) for r in a]!=labels for a in acc.values()):raise ValueError('Matched forecast labels differ')
    return dict(results={k:summarize(v) for k,v in pred.items()},
                accuracy={k:scores([z['yes'] for z in a],[z['p'] for z in a]) for k,a in acc.items()},
                paired={k:paired(pred['raw'],pred[k]) for k in MODES if k!='raw'})

def run(root,bar_manifest,july_manifest,july_lighter,august_manifest,august_lighter,prior_report):
    bars=load_bars(bar_manifest);prior=checked(prior_report,PRIOR_SHA)
    jx,_=load_explicit(july_manifest,JULY_EXPLICIT_SHA);jl=load_lighter(july_lighter);jo,je=load_markets(root)
    jt=[r for r in jo if r[1]['close'] in jx and r[1]['close'] in jl and eligible(r,ts('2026-08-01'))]
    ax,_=load_explicit(august_manifest,AUGUST_SHA,expected_calendar=august_calendar(),checkpoint_seconds=480)
    al=validate_lighter(checked(august_lighter,LIGHTER_FEATURE_SHA));ao,ae=load_august(root)
    a=[r for r in ao if r['close'] in ax and r['close'] in al]
    jvol={r[1]['close']:recent_magnitude(bars,int(r[1]['close'])-270,270) for r in jt}
    avol={r['close']:recent_magnitude(bars,int(r['close'])-510,510) for r in a}
    jm=[r for r in jt if jvol[r[1]['close']] is not None];am=[r for r in a if avol[r['close']] is not None]
    counts=(len(jt),len(jm),days(jm),len(a),len(am),count_days(am))
    if counts!=tuple(prior[k] for k in ('july_original','july_matched','july_days','aug_original','aug_matched','aug_days')):raise ValueError('M151 matched coverage mismatch')
    out=dict(scope='Frozen reused historical transfer stress, no live or actual fills.',source_sha=BAR_SHA,prior_sha=PRIOR_SHA,july_matched=len(jm),aug_matched=len(am),results={},authorizes_orders=False,authorizes_promotion=False,no_trade=dict(trades=0,pnl=0.))
    if not qualified(len(jm),days(jm),len(am),count_days(am)):return dict(out,qualification='INSUFFICIENT_COVERAGE')
    for fee in FEE:
        bt=[r for p in jm if (r:=extend(p,je,None,fee))['options']]
        et=[r for p in jm if (r:=extend(p,je,jx,fee))['options']]
        ba=[extend_august(p,ae,None,fee) for p in am]
        ea=[extend_august(p,ae,ax,fee) for p in am]
        r=case(bt,ba,et,ea,jvol,avol,prior['results'][fee]['results'])
        out['results'][fee]=r
        print(fee,r.get('accuracy'),{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in r.get('results',{}).items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','bar-manifest','july-manifest','july-lighter','august-manifest','august-lighter','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external output required')
    r=run(a.archive_root,a.bar_manifest,a.july_manifest,a.july_lighter,a.august_manifest,a.august_lighter,a.prior_report)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
