"""M168: one-feature explicit/inferred source taker imbalance market anchor."""
import argparse,json,math
from pathlib import Path
from king_source_ensemble import AUGUST_SHA,JULY_REPORT_SHA,AUGUST_REPORT_SHA
from king_explicit_micro_compare import load_explicit,load_lighter,load_markets,extend,calendar
from king_aug_explicit_compare import (august_calendar,load_august,validate_lighter,extend_august,LIGHTER_FEATURE_SHA,JULY_EXPLICIT_SHA)
from king_paired_walkforward import eligible,days,ts
from king_aug_micro_context import eligible_single,count_days
from king_daily_micro_context import qualified_day
from king_quote_calibration import checked
from king_reverse_factorization import market_example,market_inputs,fit_reverse,decode,summarize
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,predict_binary
from king_debit_cap import FEE,replay
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_source_direction import scores
from king_coinflip_diagnostic import paired_bootstrap
from king_monotone_price import sigmoid
NAMES=('base','raw','lighter','explicit','mean_flow')

def flow_values(light,explicit):
    a,b=light[5],explicit[5]
    if not all(math.isfinite(v) and -1<=v<=1 for v in (a,b)):raise ValueError('Invalid source imbalance')
    return dict(lighter=a,explicit=b,mean_flow=(a+b)/2)

def fit_models(rows,light,explicit):
    xy=[market_example(r,8) for r in rows];y=[b for _,b in xy]
    m=fit_reverse(rows,8)
    if m is None:return None
    x=[(z[0],flow_values(light[r['close']],explicit[r['close']])) for r,(z,_) in zip(rows,xy)]
    mods={k:fit_anchor([[p,v[k]] for p,v in x],y) for k in ('lighter','explicit','mean_flow')}
    if any(v is None for v in mods.values()):return None
    _,_,w,l=m
    return mods,w,l

def predict(rows,light,explicit,m):
    mods,w,l=m;pred={k:[] for k in NAMES if k!='base'};fc=[]
    for r in rows:
        x=market_inputs(r,8);opts={k:[] for k in pred}
        if x is not None:
            y=market_example(r,8)[1];v=flow_values(light[r['close']],explicit[r['close']]);p=dict(raw=sigmoid(x[0]))
            p.update({k:anchor_predict([x[0],v[k]],m0) for k,m0 in mods.items()})
            fc.append(dict(close=r['close'],yes=y,**p))
            st=[(o,predict_binary(w,o['x'][:8]),predict_binary(l,o['x'][:8])) for o in r['options']]
            for k,q in p.items():
                for o,sw,sl in st:
                    u=q if o['side']=='yes' else 1-q;s,b=decode(u,sw,sl);opts[k].append(dict(o,s=s,p=b))
        for k in pred:pred[k].append(dict(r,options=opts[k]))
    return pred,fc

def describe(pred,fc):
    y=[r['yes'] for r in fc];d=[r['close']//86400 for r in fc];p=[r['raw'] for r in fc]
    return dict(results={k:summarize(v) for k,v in pred.items()},
                accuracy={k:scores(y,[r[k] for r in fc]) for k in NAMES if k!='base'},
                paired_forecast={k:paired_bootstrap(y,[r[k] for r in fc],p,d) for k in ('lighter','explicit','mean_flow')},
                paired_value={k:paired(pred['raw'],pred[k]) for k in ('lighter','explicit','mean_flow')})

def run_case(folds,ev_train,ev_target,train_light,train_exp,target_light,target_exp,expand_train,expand_target,fee,prior):
    hist=[];pred={k:[] for k in NAMES};fc=[];qualified=0
    for tr,ta in folds:
        bt=[r for p in tr if (r:=expand_train(p,ev_train,None,fee))['options']];ba=[expand_target(p,ev_target,None,fee) for p in ta]
        base=probabilities(ba,fit(bt,8));hist.extend(base)
        m=fit_models(bt,train_light,train_exp)
        if m is None:continue
        qualified+=1
        pp,f=predict(ba,target_light,target_exp,m)
        pred['base'].extend(base);fc.extend(f)
        for k,v in pp.items():pred[k].extend(v)
    if json.loads(json.dumps(replay(hist)))!=prior['replay']:raise ValueError('Exact original base replay mismatch')
    if qualified<len(folds) or len(fc)<500:
        return dict(qualification='INSUFFICIENT_MATCHED_REVERSE_STATES',qualified=qualified,total_folds=len(folds),matched=len(fc))
    return describe(pred,fc)

def folds(rows,cal,close,eligible_at,count_days,ref):
    out=[];coverage={}
    for day in cal[7:]:
        t=ts(day);tr=[r for r in rows if eligible_at(r,t)];ta=[r for r in rows if t<=close(r)<t+86400]
        coverage[day]=dict(train=len(tr),train_days=count_days(tr),target=len(ta),qualified=qualified_day(len(tr),count_days(tr),len(ta)))
        if coverage[day]['qualified']:out.append((tr,ta))
    if coverage!=ref:raise ValueError('Original daily cohort mismatch')
    return out

def run(root,july_manifest,july_lighter,august_manifest,august_lighter,july_report,august_report):
    jx,_=load_explicit(july_manifest,JULY_EXPLICIT_SHA);jl=load_lighter(july_lighter);jo,je=load_markets(root)
    j=[r for r in jo if r[1]['close'] in jx and r[1]['close'] in jl]
    ax,_=load_explicit(august_manifest,AUGUST_SHA,expected_calendar=august_calendar(),checkpoint_seconds=480)
    al=validate_lighter(checked(august_lighter,LIGHTER_FEATURE_SHA));ao,ae=load_august(root)
    a=[r for r in ao if r['close'] in ax and r['close'] in al]
    jr=checked(july_report,JULY_REPORT_SHA);ar=checked(august_report,AUGUST_REPORT_SHA)
    if len(j)!=jr['matched'] or len(a)!=ar['matched']:raise ValueError('Source cohort mismatch')
    jt=[r for r in j if eligible(r,ts('2026-08-01'))]
    if len(jt)!=ar['frozen']['july_training'] or days(jt)!=ar['frozen']['july_days']:raise ValueError('Frozen source cohort mismatch')
    jf=folds(j,calendar(),lambda r:r[1]['close'],eligible,days,jr['daily_coverage'])
    af=folds(a,august_calendar(),lambda r:r['close'],eligible_single,count_days,ar['daily_coverage'])
    out=dict(scope='Historical source flow market-anchor ablation only, not new labels or actual fills.',july_report_sha=JULY_REPORT_SHA,august_report_sha=AUGUST_REPORT_SHA,july_matched=len(j),august_matched=len(a),results={},authorizes_orders=False,authorizes_promotion=False,no_trade=dict(trades=0,pnl=0.))
    for fee in FEE:
        out['results'][fee]={}
        for tag,fs,et,ea,tl,tx,al0,ax0,ex1,ex2,ref in (
            ('july',jf,je,je,jl,jx,jl,jx,extend,extend,jr['results'][fee]['base']),
            ('august',af,ae,ae,al,ax,al,ax,extend_august,extend_august,ar['daily'][fee]['results']['base']),
            ('frozen',[(jt,a)],je,ae,jl,jx,al,ax,extend,extend_august,ar['frozen']['results'][fee]['results']['base'])):
            q=run_case(fs,et,ea,tl,tx,al0,ax0,ex1,ex2,fee,ref);out['results'][fee][tag]=q
            print(fee,tag,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in q.get('results',{}).items()},q.get('accuracy'),flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','july-manifest','july-lighter','august-manifest','august-lighter','july-report','august-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,a.july_manifest,a.july_lighter,a.august_manifest,a.august_lighter,a.july_report,a.august_report)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
