"""M110: fixed earlier auxiliary coefficient priors for daily matched source features."""
import argparse,json,math
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from king_daily_micro_context import load,qualified_day
from king_pooled_joint import SPECS,stamp,make_row
from king_transfer import aux_eligible
from king_paired_walkforward import eligible,days,ts
from king_quote_calibration import checked
from king_debit_cap import FEE,resized,replay
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,quality,diagnostic
from king_debit_attribution import tape,metrics
M109_SHA='be58a23fd49c6a8f82672f481b3961dc485bd13f28ee98e86f49e66b2e7c800a'

def prior_vector(b,n):
    b=np.asarray(b,dtype=float)
    if n not in (8,14) or b.shape!=(9,) or not np.isfinite(b).all():raise ValueError('Invalid common coefficient prior')
    return np.r_[b,np.zeros(n-8)]

def auxiliary_for_fee(root,kind):
    rows=[];seen=set();closes=set();coverage={}
    for name,sha,lo,hi,count,part in SPECS[:5]:
        if part!='train' or ts(hi)>ts('2026-07-01'):raise ValueError('Unexpected earlier archive')
        d=checked(root/('KalshiEdge_BTC480_'+name+'.json'),sha)
        rs=[x for v in d['days'].values() for x in v['data']] if 'days' in d else d['data']
        if len(rs)!=count:raise ValueError('Unexpected archive count')
        n=0
        for item in rs:
            ticker=item['row']['ticker'];ev=item['evidence'] if 'evidence' in item else d['evidence'][ticker]
            r=make_row(item,ev,stamp(lo),stamp(hi))
            if ticker in seen or r['close'] in closes:raise ValueError('Duplicate auxiliary market')
            seen.add(ticker);closes.add(r['close'])
            if not aux_eligible(r):continue
            r=resized(r,ev,kind)
            if r['options']:rows.append(r);n+=1
        coverage[name]=dict(original=count,matched=n)
    if kind=='centicent' and len(rows)!=13964:raise ValueError('Direct auxiliary coverage changed')
    return rows,coverage

def examples(rows,n,cond):
    x=[];y=[];w=[]
    for r in rows:
        opts=[o for o in r['options'] if not cond or o['supported']]
        for o in opts:
            z=o['x'][:n]
            if len(z)!=n or not all(math.isfinite(v) for v in z):raise ValueError('Invalid point-in-time input')
            x.append(z);y.append(o['won'] if cond else int(o['supported']));w.append(1/len(opts))
    if len(y)<40 or min(sum(y),len(y)-sum(y))<10:raise ValueError('Insufficient support or outcome classes')
    return np.asarray(x),np.asarray(y),np.asarray(w)

def fit_prior(aux,target,n,cond):
    ax,ay,aw=examples(aux,8,cond);x,y,w=examples(target,n,cond)
    sc=StandardScaler().fit(x,sample_weight=w)
    az=(ax-sc.mean_[:8])/sc.scale_[:8]
    prior=LogisticRegression(C=.05,max_iter=1000).fit(az,ay,sample_weight=aw)
    if list(prior.classes_)!=[0,1]:raise ValueError('Unexpected prior classes')
    b0=prior_vector(np.r_[prior.intercept_[0],prior.coef_[0]],n)
    z=np.column_stack([np.ones(len(x)),sc.transform(x)])
    def loss(b):
        v=z@b;delta=b-b0
        return float(np.sum(w*(np.logaddexp(0,v)-y*v))+10*(delta@delta)),z.T@(w*(expit(v)-y))+20*delta
    opt=minimize(loss,b0,jac=True,method='L-BFGS-B')
    if not opt.success or not np.isfinite(opt.x).all():raise ValueError('Target adaptation failed')
    return sc,opt.x

def predict_stage(m,x):
    sc,b=m;z=np.r_[1.,sc.transform([x[:len(b)-1]])[0]]
    return float(expit(z@b))

def predict_rows(rows,models):
    return [dict(r,options=[dict(o,s=predict_stage(models[0],o['x']),p=predict_stage(models[1],o['x'])) for o in r['options']]) for r in rows]

def run(root,manifest,identity,prior_report):
    ref=checked(prior_report,M109_SHA)
    ms,ids,included,orig,ev,matched,features=load(root,manifest,identity)
    out=dict(scope='Fixed common coefficient prior plus independent inferred-source features, reused July historical support proxies; no actual fills, orders or independent holdout.',source_sha=ms,identity_sha=ids,matched=len(matched),included_days=included,auxiliary={},daily_coverage={},results={},quality={},diagnostic={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for kind in FEE:
        aux,coverage=auxiliary_for_fee(root,kind)
        if {r['close'] for r in aux}&{p[1]['close'] for p in matched}:raise ValueError('Auxiliary overlap')
        out['auxiliary'][kind]=dict(matched=len(aux),coverage=coverage)
        def extend(p):
            a=resized(p[1],ev[p[1]['close']],kind)
            a['options']=[dict(o,x=o['x']+[z*(1 if o['side']=='yes' else -1) for z in features[a['close']]]) for o in a['options']]
            return a
        pred={k:[] for k in ('base','external','prior','external_prior')};qualified=0
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo)
            training=[p for p in matched if eligible(p,t)];target=[p for p in matched if t<=p[0]['close']<t+86400]
            ok=qualified_day(len(training),days(training),len(target))
            out['daily_coverage'][lo]=dict(train=len(training),train_days=days(training),target=len(target),qualified=ok)
            if not ok:continue
            qualified+=1
            tr=[r for p in training if (r:=extend(p))['options']];ta=[extend(p) for p in target]
            for tag,n in (('base',8),('external',14)):pred[tag].extend(probabilities(ta,fit(tr,n)))
            for tag,n in (('prior',8),('external_prior',14)):
                pred[tag].extend(predict_rows(ta,[fit_prior(aux,tr,n,c) for c in (False,True)]))
        if qualified<7 or len(pred['base'])<500:raise ValueError('Insufficient matched coverage')
        if out['daily_coverage']!=ref['daily_coverage']:raise ValueError('M109 coverage changed')
        out['results'][kind]={}
        for k,r in pred.items():
            a=replay(r);m=metrics(tape(r))
            if any(round(m[q],5)!=a[q] for q in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
            out['results'][kind][k]=dict(replay=a,concentration=m,leave_one_day_out=[min(a['pnl']-v for v in a['daily_net'].values()),max(a['pnl']-v for v in a['daily_net'].values())])
            if k in ('base','external') and json.loads(json.dumps(out['results'][kind][k]))!=ref['results'][kind][k]:raise ValueError('M109 exact comparator mismatch')
        out['quality'][kind]={k:quality(r) for k,r in pred.items()};out['diagnostic'][kind]={k:diagnostic(r) for k,r in pred.items()}
        out['paired'][kind]={k:paired(pred[a],pred[b]) for k,a,b in (('base_prior','base','prior'),('external_prior','external','external_prior'),('prior_external_prior','prior','external_prior'))}
        print(kind,{k:{q:r['replay'][q] for q in ('intents','supported','wins','pnl','spent','drawdown')} for k,r in out['results'][kind].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','manifest','identity','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external output required')
    r=run(a.archive_root,a.manifest,a.identity,a.prior_report)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
