"""M156: fixed all-market anchored settlement estimates and coherent value research."""
import argparse,json,math
from pathlib import Path
import numpy as np
from scipy.special import expit
from scipy.optimize import minimize
from sklearn.preprocessing import StandardScaler
from king_source_sequence import BAR_SHA,load_bars
from king_source_dispersion import recent_magnitude
from king_source_direction import scores
from king_dispersion_value import add_dispersion
from king_source_ensemble import AUGUST_SHA,JULY_REPORT_SHA,AUGUST_REPORT_SHA
from king_explicit_micro_compare import load_explicit,load_lighter,load_markets,extend,calendar
from king_aug_explicit_compare import (august_calendar,load_august,validate_lighter,extend_august,LIGHTER_FEATURE_SHA,JULY_EXPLICIT_SHA)
from king_paired_walkforward import eligible,days,ts
from king_aug_micro_context import count_days,eligible_single
from king_daily_micro_context import qualified_day
from king_quote_calibration import checked
from king_common_dynamics import fit,paired
from king_debit_cap import FEE,replay
from king_joint_depth import probabilities,predict_binary
from king_reverse_factorization import market_example,fit_reverse,decode,summarize
PRIOR_SHA='fa472150b3a9c864056ad773fa142aec16d8f855105b32f4f04766ed37af6c3d'
MODES=('raw','common','common_disp','anchor_explicit_disp')

def model_features(row,n,mag,use_disp):
    x,y=market_example(row,n)
    if x is not None and use_disp:
        if not math.isfinite(mag) or mag<0:raise ValueError('Invalid dispersion')
        v=math.log1p(10000*mag);x=[*x,v,x[4]*v]
    return x,y

def fit_anchor(xs,ys):
    if len(ys)<40 or min(sum(ys),len(ys)-sum(ys))<10:return None
    x=np.array(xs,float);y=np.array(ys,float)
    sc=StandardScaler().fit(x[:,1:]);z=np.column_stack([np.ones(len(x)),sc.transform(x[:,1:])]);base=x[:,0]
    def obj(b):
        v=base+z@b
        return float(np.sum(np.logaddexp(0,v)-y*v)+30*(b@b)),z.T@(expit(v)-y)+60*b
    m=minimize(obj,np.zeros(z.shape[1]),jac=True,method='L-BFGS-B')
    if not m.success or not np.isfinite(m.x).all():raise ValueError('Fixed market offset fit failed')
    return sc,m.x

def anchor_predict(x,m):
    if m is None:return float(expit(x[0]))
    sc,b=m;z=np.r_[1.,sc.transform([x[1:]])[0]]
    return float(expit(x[0]+z@b))

def predict_model(rows,base,n,mag,m,use_disp,w,l):
    pred=[];acc=[]
    if len(rows)!=len(base):raise ValueError('Mismatched rows')
    for r,b in zip(rows,base):
        if r['close']!=b['close']:raise ValueError('Mismatched close')
        x,y=model_features(r,n,mag[r['close']],use_disp);opts=[]
        if x is not None:
            p=anchor_predict(x,m)
            acc.append(dict(close=r['close'],yes=y,p=p))
            for o in b['options']:
                u=p if o['side']=='yes' else 1-p
                s,q=decode(u,predict_binary(w,o['x'][:8]),predict_binary(l,o['x'][:8]))
                opts.append(dict(o,p=q,s=s))
        pred.append(dict(b,options=opts))
    return pred,acc

def run_case(rows,ev,vol,fs,expand,cal,close,elig,dc,prior,fee):
    names=('base','explicit_disp')
    hist={k:[] for k in names};pred={k:[] for k in (*names,*MODES)};acc={k:[] for k in MODES};cov={}
    for day in cal[7:]:
        t=ts(day);tr=[p for p in rows if elig(p,t)];ta=[p for p in rows if t<=close(p)<t+86400]
        if not qualified_day(len(tr),dc(tr),len(ta)):continue
        def ext(p,k):
            r=expand(p,ev,fs['explicit'] if k=='explicit' else None,fee)
            return r
        bt=[r for p in tr if (r:=ext(p,'base'))['options']];ba=[ext(p,'base') for p in ta]
        et=[r for p in tr if (r:=ext(p,'explicit'))['options']];ea=[ext(p,'explicit') for p in ta]
        fd=[add_dispersion(r,vol[r['close']]) for r in et];fa=[add_dispersion(r,vol[r['close']]) for r in ea]
        controls=dict(base=probabilities(ba,fit(bt,8)),explicit_disp=probabilities(fa,fit(fd,16)))
        for k,v in controls.items():hist[k].extend(v)
        reverse=fit_reverse(bt,8)
        models={}
        for mode,r,n,v in (('common',bt,8,False),('common_disp',bt,8,True),('explicit_disp',et,14,True)):
            ex=[model_features(z,n,vol[z['close']],v) for z in r]
            x,y=zip(*ex);models[mode]=fit_anchor(x,y)
        ok=reverse is not None and all(m is not None for m in models.values())
        cov[day]=dict(train=len(tr),target=len(ta),qualified=ok)
        if not ok:continue
        _,_,w,l=reverse
        for k,v in controls.items():pred[k].extend(v)
        # Explicit-disp factorized control has its own key; avoid conflating with anchored mode.
        for mode,r,n,v in (('raw',ba,8,False),('common',ba,8,False),('common_disp',ba,8,True),('anchor_explicit_disp',ea,14,True)):
            k=mode
            source='explicit_disp' if mode=='anchor_explicit_disp' else mode
            pp,aa=predict_model(r,ba,n,vol,models.get(source),v,w,l)
            pred[k].extend(pp);acc[k].extend(aa)
    for k,v in hist.items():
        if json.loads(json.dumps(replay(v)))!=prior[k]['replay']:raise ValueError('Original M149 control mismatch '+k)
    nd=sum(v['qualified'] for v in cov.values());nm=len(pred['base'])
    out=dict(coverage=cov,qualified_days=nd,matched=nm,results={},accuracy={})
    if nd<7 or nm<500:return dict(out,qualification='INSUFFICIENT_MATCHED_SUPPORT')
    pkeys=('base','explicit_disp','raw','common','common_disp','anchor_explicit_disp')
    out['results']={k:summarize(pred[k]) for k in pkeys}
    for k,v in acc.items():
        if [(r['close'],r['yes']) for r in v]!=[(r['close'],r['yes']) for r in acc['raw']]:raise ValueError('Unmatched market forecast labels')
        out['accuracy'][k]=scores([r['yes'] for r in v],[r['p'] for r in v])
    out['paired']={k:paired(pred['raw'],pred[k]) for k in ('common','common_disp','anchor_explicit_disp')}
    return out

def run(root,manifest,july_manifest,july_lighter,august_manifest,august_lighter,prior_report):
    bars=load_bars(manifest);prior=checked(prior_report,PRIOR_SHA)
    jx,_=load_explicit(july_manifest,JULY_EXPLICIT_SHA);jl=load_lighter(july_lighter);jo,je=load_markets(root)
    j=[r for r in jo if r[1]['close'] in jx and r[1]['close'] in jl]
    ax,_=load_explicit(august_manifest,AUGUST_SHA,expected_calendar=august_calendar(),checkpoint_seconds=480);al=validate_lighter(checked(august_lighter,LIGHTER_FEATURE_SHA));ao,ae=load_august(root)
    a=[r for r in ao if r['close'] in ax and r['close'] in al]
    out=dict(scope='Historical earlier-only all-market anchored settlement and coherent modeled acquisition support; no actual fills or independent evidence.',bar_sha=BAR_SHA,prior_sha=PRIOR_SHA,cases={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for tag,rows,ev,fs,ex,cal,close,elig,dc,h in (
        ('july',j,je,{'explicit':jx},extend,calendar(),lambda r:r[1]['close'],eligible,days,270),
        ('august',a,ae,{'explicit':ax},extend_august,august_calendar(),lambda r:r['close'],eligible_single,count_days,510)):
        vol={close(r):recent_magnitude(bars,int(close(r))-h,h) for r in rows};matched=[r for r in rows if vol[close(r)] is not None]
        if len(matched)!=prior['cases'][tag]['matched']:raise ValueError('Original matched dispersion cohort mismatch')
        out['cases'][tag]={}
        for fee in FEE:
            r=run_case(matched,ev,vol,fs,ex,cal,close,elig,dc,prior['cases'][tag]['results'][fee]['results'],fee)
            out['cases'][tag][fee]=r
            print(tag,fee,{k:(v['accuracy'],v['brier'],v['logloss']) for k,v in r['accuracy'].items()},{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in r['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','manifest','july-manifest','july-lighter','august-manifest','august-lighter','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,a.manifest,a.july_manifest,a.july_lighter,a.august_manifest,a.august_lighter,a.prior_report)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
