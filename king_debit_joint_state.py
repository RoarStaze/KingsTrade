"""M135/M136: fixed M80 three-state probability model on size-specific historical support."""
import argparse,json,math
from datetime import date,timedelta
from pathlib import Path
from king_paired_joint_state import fit_joint,predict as joint_predict
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities
from king_debit_cap import FEE,replay
from king_reverse_factorization import summarize
from king_daily_micro_context import qualified_day
from king_explicit_micro_compare import load_explicit,load_lighter,load_markets,extend as extend_july,calendar
from king_aug_explicit_compare import (
    load_august,validate_lighter,extend_august,LIGHTER_FEATURE_SHA,JULY_EXPLICIT_SHA,august_calendar)
from king_aug_micro_context import eligible_single,count_days,load as load_aug
from king_paired_walkforward import ts,eligible,days
from king_source_ensemble import AUGUST_SHA,JULY_REPORT_SHA,AUGUST_REPORT_SHA,NAMES
from king_frozen_micro_context import TARGETS,load_block,extend,disjoint
from king_reverse_replication import INPUT_SHA,PRIOR_SHA
from king_quote_calibration import checked

def truncate(rows,n):
    if n not in (8,14):raise ValueError('Unexpected feature dimension')
    out=[]
    for r in rows:
        opts=[]
        for o in r['options']:
            if len(o['x'])<n or not all(math.isfinite(v) for v in o['x'][:n]):raise ValueError('Invalid features')
            opts.append(dict(o,x=o['x'][:n]))
        out.append(dict(r,options=opts))
    return out

def fit_predict_joint(train,target,n):
    m=fit_joint(truncate(train,n))
    return None if m is None else joint_predict(truncate(target,n),m)

def score(rows,targets,ev,features,expand,cal,close,eligible_at,count_days_fn,fee,prior,minimum):
    """Daily fixed model. Reproduce full baseline even when a challenger class is unavailable."""
    base={k:[] for k in features};joint={k:[] for k in features};unfiltered={k:[] for k in features};cov={}
    for day in cal:
        t=ts(day);tr=[r for r in rows if eligible_at(r,t)];ta=[r for r in targets if t<=close(r)<t+86400]
        ok=qualified_day(len(tr),count_days_fn(tr),len(ta))
        if not ok:
            cov[day]=dict(train=len(tr),train_days=count_days_fn(tr),target=len(ta),baseline_qualified=False,qualified=False)
            continue
        base_day={};joint_day={}
        for k,f in features.items():
            n=8 if k=='base' else 14
            train=[r for p in tr if (r:=expand(p,ev,f,fee))['options']]
            target=[expand(p,ev,f,fee) for p in ta]
            b=probabilities(target,fit(train,n));unfiltered[k].extend(b)
            base_day[k]=b;joint_day[k]=fit_predict_joint(train,target,n)
        full=all(v is not None for v in joint_day.values())
        cov[day]=dict(train=len(tr),train_days=count_days_fn(tr),target=len(ta),baseline_qualified=True,qualified=full)
        if full:
            for k in features:
                base[k].extend(base_day[k]);joint[k].extend(joint_day[k])
    for k,r in unfiltered.items():
        if json.loads(json.dumps(replay(r)))!=prior[k]['replay']:raise ValueError('Exact baseline reproduction failed '+k)
    nd=sum(v['qualified'] for v in cov.values());nm=len(base['base'])
    out=dict(coverage=cov,qualified_days=nd,matched=nm,results={})
    if nd<minimum[1] or nm<minimum[0]:return dict(out,qualification='INSUFFICIENT_MATCHED_SUPPORT_STATES')
    for k,b in base.items():
        j=joint[k]
        out['results'][k]=dict(factorized=summarize(b),joint=summarize(j),paired=paired(b,j))
    return out

def run(root,july_manifest,july_lighter,august_manifest,august_lighter,july_report,august_report,later_manifest,later_report):
    jx,_=load_explicit(july_manifest,JULY_EXPLICIT_SHA);jl=load_lighter(july_lighter);jo,je=load_markets(root)
    j=[r for r in jo if r[1]['close'] in jx and r[1]['close'] in jl]
    ax,_=load_explicit(august_manifest,AUGUST_SHA,expected_calendar=august_calendar(),checkpoint_seconds=480)
    al=validate_lighter(checked(august_lighter,LIGHTER_FEATURE_SHA));ao,ae=load_august(root)
    a=[r for r in ao if r['close'] in ax and r['close'] in al]
    jr=checked(july_report,JULY_REPORT_SHA);ar=checked(august_report,AUGUST_REPORT_SHA)
    if len(j)!=jr['matched'] or len(a)!=ar['matched']:raise ValueError('Unexpected matched cohorts')
    jf=dict(base=None,lighter=jl,explicit=jx);af=dict(base=None,lighter=al,explicit=ax)
    d=checked(later_manifest,INPUT_SHA);prior=checked(later_report,PRIOR_SHA)
    if set(d)!=set(['train',*TARGETS]):raise ValueError('Unexpected fixed later blocks')
    inputs={k:(later_manifest.parent/v['manifest'],v['manifest_sha'],later_manifest.parent/v['identity'],v['identity_sha']) for k,v in d.items()}
    _,_,ev,matched,feat=load_aug(root,*inputs['train']);allrows=list(matched);blocks={}
    for tag,spec in TARGETS.items():
        _,_,e,m,f=load_block(root,*inputs[tag],spec)
        disjoint(allrows,m);allrows.extend(m);ev.update(e);feat.update(f);blocks[tag]=m
    allrows.sort(key=lambda r:r['close'])
    # Preserve original M118 input expansion, which always has external features; model slices its own dimension.
    def expand_later(p,e,f,fee):return extend(p,e,feat,fee)
    out=dict(scope='Fixed M80 multinomial support and settlement probability on size-specific historical print support proxies; no actual fills, protected outcomes, independent holdout, or orders.',
        july_report_sha=JULY_REPORT_SHA,august_report_sha=AUGUST_REPORT_SHA,later_report_sha=PRIOR_SHA,
        july_daily={},august_daily={},later={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        out['july_daily'][fee]=score(j,j,je,jf,extend_july,calendar()[7:],lambda r:r[1]['close'],eligible,days,fee,jr['results'][fee],(500,7))
        out['august_daily'][fee]=score(a,a,ae,af,extend_august,august_calendar()[7:],lambda r:r['close'],eligible_single,count_days,fee,ar['daily'][fee]['results'],(500,7))
        for tag,spec in TARGETS.items():
            lo,hi=date.fromisoformat(spec[2]),date.fromisoformat(spec[3]);cal=[(lo+timedelta(days=i)).isoformat() for i in range((hi-lo).days)]
            out['later'].setdefault(tag,{})[fee]=score(allrows,blocks[tag],ev,dict(base=None,external=feat),expand_later,cal,lambda r:r['close'],eligible_single,count_days,fee,prior['blocks'][tag]['results'][fee],(200,4))
        for name,b in [('july',out['july_daily'][fee]),('august',out['august_daily'][fee])]+[(tag,out['later'][tag][fee]) for tag in TARGETS]:
            print(name,fee,b['qualified_days'],b['matched'],{k:{z:(v[z]['replay']['supported'],v[z]['replay']['wins'],v[z]['replay']['pnl']) for z in ('factorized','joint')} for k,v in b['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','july-manifest','july-lighter','august-manifest','august-lighter','july-report','august-report','later-manifest','later-report','output'):
        p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,a.july_manifest,a.july_lighter,a.august_manifest,a.august_lighter,a.july_report,a.august_report,a.later_manifest,a.later_report)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
