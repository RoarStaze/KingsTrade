"""M133/M134: fixed independent-source ensemble research on historical support proxies."""
import argparse,json,math
from pathlib import Path
from king_explicit_micro_compare import load_explicit,load_lighter,load_markets,extend,calendar
from king_aug_explicit_compare import (august_calendar,load_august,validate_lighter,extend_august,
    LIGHTER_FEATURE_SHA,JULY_EXPLICIT_SHA,training_before)
from king_paired_walkforward import eligible,days,ts
from king_aug_micro_context import count_days,eligible_single
from king_daily_micro_context import qualified_day
from king_quote_calibration import checked
from king_common_dynamics import fit,paired
from king_debit_cap import FEE,replay
from king_debit_attribution import tape,metrics
from king_joint_depth import probabilities,quality,diagnostic

AUGUST_SHA='6cbc40d327bc6aff763b12ba3b50ef89e7e2b8b481b1d03f7c94f6d4e0fb0606'
JULY_REPORT_SHA='26d57b3a47eafc10056c8992219a8d252c0aedafd2bbdd9d1fd7d0403e9dffc4'
AUGUST_REPORT_SHA='7e2d89e4fa8f8fc51331f4e6918377d8013fdf5cc20702216349916945f536ec'
NAMES=('base','lighter','explicit')
MODES=('mixture','minimum')

def fuse_probability(s1,p1,s2,p2,mode):
    if any(not math.isfinite(v) or not 0<=v<=1 for v in (s1,p1,s2,p2)):
        raise ValueError('Invalid source probabilities')
    if mode=='minimum':return min(s1,s2),min(p1,p2)
    if mode!='mixture':raise ValueError('Unknown fixed ensemble')
    s=(s1+s2)/2
    return s,((s1*p1+s2*p2)/2/s if s else 0.)

def fuse(a,b,mode):
    if len(a)!=len(b):raise ValueError('Unmatched market counts')
    out=[]
    for x,y in zip(a,b):
        if any(x[k]!=y[k] for k in ('close','receipt','at')) or len(x['options'])!=len(y['options']):
            raise ValueError('Unmatched market clocks or sides')
        opts=[]
        for u,v in zip(x['options'],y['options']):
            if any(u[k]!=v[k] for k in ('side','price','cost','qty','debit','supported','won')):
                raise ValueError('Unmatched side, cost, support or settlement')
            s,p=fuse_probability(u['s'],u['p'],v['s'],v['p'],mode)
            opts.append(dict(u,s=s,p=p))
        out.append(dict(x,options=opts))
    return out

def report_set(pred,prior):
    results={};q={};d={}
    for k in NAMES:
        a=replay(pred[k])
        if json.loads(json.dumps(a))!=prior[k]['replay']:
            raise ValueError('Baseline replay mismatch '+k)
    all_pred=dict(pred,**{k:fuse(pred['explicit'],pred['lighter'],k) for k in MODES})
    for k,r in all_pred.items():
        a=replay(r);m=metrics(tape(r))
        if any(round(m[z],5)!=a[z] for z in ('intents','supported','wins','pnl','spent','expected')):
            raise ValueError('Tape replay mismatch')
        results[k]=dict(replay=a,concentration=m,leave_one_day_out=[
            min(a['pnl']-v for v in a['daily_net'].values()),max(a['pnl']-v for v in a['daily_net'].values())])
        q[k]=quality(r);d[k]=diagnostic(r)
    return dict(results=results,quality=q,diagnostic=d,paired={
        a+'_'+b:paired(all_pred[a],all_pred[b]) for a in NAMES for b in MODES})

def fit_predict(train,target,ev,features,expand,kind):
    pred={}
    for k in NAMES:
        ft=features[k];n=8 if ft is None else 14
        tr=[r for p in train if (r:=expand(p,ev,ft,kind))['options']]
        ta=[expand(p,ev,ft,kind) for p in target]
        pred[k]=probabilities(ta,fit(tr,n))
    return pred

def daily(rows,ev,features,expand,cal,close,eligible_at,count_days,fee):
    pred={k:[] for k in NAMES};cov={}
    for day in cal[7:]:
        t=ts(day);tr=[r for r in rows if eligible_at(r,t)];ta=[r for r in rows if t<=close(r)<t+86400]
        ok=qualified_day(len(tr),count_days(tr),len(ta))
        cov[day]=dict(train=len(tr),train_days=count_days(tr),target=len(ta),qualified=ok)
        if ok:
            p=fit_predict(tr,ta,ev,features,expand,fee)
            for k in NAMES:pred[k].extend(p[k])
    if sum(v['qualified'] for v in cov.values())<7 or len(pred['base'])<500:
        raise ValueError('Insufficient fixed matched coverage')
    return pred,cov

def run(root,july_manifest,july_lighter,august_manifest,august_lighter,july_report,august_report):
    jx,_=load_explicit(july_manifest,JULY_EXPLICIT_SHA);jl=load_lighter(july_lighter);jo,je=load_markets(root)
    j=[r for r in jo if r[1]['close'] in jx and r[1]['close'] in jl]
    ax,_=load_explicit(august_manifest,AUGUST_SHA,expected_calendar=august_calendar(),checkpoint_seconds=480)
    al=validate_lighter(checked(august_lighter,LIGHTER_FEATURE_SHA));ao,ae=load_august(root)
    a=[r for r in ao if r['close'] in ax and r['close'] in al]
    jr=checked(july_report,JULY_REPORT_SHA);ar=checked(august_report,AUGUST_REPORT_SHA)
    if len(j)!=jr['matched'] or len(a)!=ar['matched'] or {r[1]['close'] for r in j}&{r['close'] for r in a}:
        raise ValueError('Unexpected matched cohorts')
    jf=dict(base=None,lighter=jl,explicit=jx);af=dict(base=None,lighter=al,explicit=ax)
    cut=ts('2026-08-01');jtrain=[r for r in j if eligible(r,cut)]
    if len(jtrain)!=ar['frozen']['july_training'] or days(jtrain)!=ar['frozen']['july_days'] or len(jtrain)<500 or days(jtrain)<7:raise ValueError('Unexpected frozen training')
    out=dict(scope='Fixed source ensembles on reused historical support proxies only; no independent holdout, actual fills, or order authorization.',
        july_matched=len(j),august_matched=len(a),july_training=len(jtrain),july_report_sha=JULY_REPORT_SHA,august_report_sha=AUGUST_REPORT_SHA,
        daily_coverage={},july_daily={},august_daily={},august_frozen={},no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        p,cov=daily(j,je,jf,extend,calendar(),lambda r:r[1]['close'],eligible,days,fee)
        if cov!=jr['daily_coverage']:raise ValueError('July coverage mismatch')
        out['daily_coverage']['july']=cov
        out['july_daily'][fee]=report_set(p,jr['results'][fee])
        p,cov=daily(a,ae,af,extend_august,august_calendar(),lambda r:r["close"],eligible_single,count_days,fee)
        if cov!=ar['daily_coverage']:raise ValueError('August coverage mismatch')
        out['daily_coverage']['august']=cov
        out['august_daily'][fee]=report_set(p,ar['daily'][fee]['results'])
        pred={}
        for k in NAMES:
            n=8 if k=='base' else 14
            tr=[r for p in jtrain if (r:=extend(p,je,jf[k],fee))['options']]
            ta=[extend_august(p,ae,af[k],fee) for p in a]
            pred[k]=probabilities(ta,fit(tr,n))
        out['august_frozen'][fee]=report_set(pred,ar['frozen']['results'][fee]['results'])
        for name in ('july_daily','august_daily','august_frozen'):
            print(name,fee,{k:{z:v['replay'][z] for z in ('supported','wins','pnl','drawdown')} for k,v in out[name][fee]['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive-root','july-manifest','july-lighter','august-manifest','august-lighter','july-report','august-report','output'):
        p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external output required')
    r=run(a.archive_root,a.july_manifest,a.july_lighter,a.august_manifest,a.august_lighter,a.july_report,a.august_report)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
