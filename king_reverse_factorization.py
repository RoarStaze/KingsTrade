"""M129: complementary settlement and outcome-conditional acquisition support research."""
import argparse,json,math
from pathlib import Path
from statistics import mean
from king_joint_depth import fit_binary,predict_binary,probabilities,quality,diagnostic
from king_common_dynamics import fit,paired
from king_debit_cap import replay,FEE
from king_debit_attribution import tape,metrics
from king_daily_micro_context import qualified_day
from king_explicit_micro_compare import load_explicit,load_lighter,load_markets,extend
from king_aug_explicit_compare import (load_august,validate_lighter,extend_august,LIGHTER_FEATURE_SHA,JULY_EXPLICIT_SHA,august_calendar)
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts,eligible,days
from king_dollar_ranking_audit import JULY_REPORT_SHA,AUG_REPORT_SHA
from king_quote_calibration import checked

def decode(p,sw,sl):
    if any(not math.isfinite(v) or not 0<=v<=1 for v in (p,sw,sl)):raise ValueError('Invalid factorized probabilities')
    win=p*sw;loss=(1-p)*sl;s=win+loss
    return min(1.,s),win/s if s else 0.

def market_inputs(row,n):
    if n not in (8,14):raise ValueError('Invalid feature dimension')
    vec=None;seen=set()
    for o in row['options']:
        if o['side'] not in ('yes','no') or o['side'] in seen or len(o['x'])<n or not all(math.isfinite(x) for x in o['x'][:n]):
            raise ValueError('Invalid market feature evidence')
        seen.add(o['side']);sign=1 if o['side']=='yes' else -1
        x=[sign*v for v in o['x'][:5]]+list(o['x'][6:8])+[sign*v for v in o['x'][8:n]]
        if vec is not None and any(not math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-12) for a,b in zip(vec,x)):
            raise ValueError('Inconsistent market feature orientation')
        vec=x
    return vec

def market_example(row,n):
    x=market_inputs(row,n);y=None
    for o in row['options']:
        if type(o['won']) is not int or o['won'] not in (0,1):raise ValueError('Invalid settlement label')
        v=o['won'] if o['side']=='yes' else 1-o['won']
        if y is not None and y!=v:raise ValueError('Inconsistent market settlement')
        y=v
    return x,y

def binary(xs,ys,w):
    if len(ys)<40 or min(sum(ys),len(ys)-sum(ys))<10:return None
    return fit_binary(xs,ys,w)

def fit_reverse(rows,n):
    ux=[];uy=[];sx={0:[],1:[]};sy={0:[],1:[]};sw={0:[],1:[]}
    for r in rows:
        x,y=market_example(r,n)
        if x is None:continue
        ux.append(x);uy.append(y)
        for v in (0,1):
            group=[o for o in r['options'] if o['won']==v]
            for o in group:
                if o['supported'] not in (False,True):raise ValueError('Invalid support label')
                sx[v].append(o['x'][:n]);sy[v].append(int(o['supported']));sw[v].append(1/len(group))
    u=binary(ux,uy,[1.]*len(uy));w=binary(sx[1],sy[1],sw[1]);l=binary(sx[0],sy[0],sw[0])
    return None if any(v is None for v in (u,w,l)) else (n,u,w,l)

def predict_reverse(rows,model):
    n,u,w,l=model;out=[]
    for r in rows:
        x=market_inputs(r,n);opts=[]
        if x is not None:
            yes=predict_binary(u,x)
            for o in r['options']:
                p=yes if o['side']=='yes' else 1-yes
                sw=predict_binary(w,o['x'][:n]);sl=predict_binary(l,o['x'][:n])
                s,c=decode(p,sw,sl);opts.append(dict(o,s=s,p=c,unconditional=p,support_if_win=sw,support_if_loss=sl))
        out.append(dict(r,options=opts))
    return out

def additional_quality(rows):
    b=[];a=[];win=[];loss=[]
    for r in rows:
        if not r['options']:continue
        o=r['options'][0];b.append((o['unconditional']-o['won'])**2);a.append(int((o['unconditional']>=.5)==bool(o['won'])))
        for o in r['options']:
            if o['won']:win.append((o['support_if_win']-int(o['supported']))**2)
            else:loss.append((o['support_if_loss']-int(o['supported']))**2)
    return dict(markets=len(b),unconditional_brier=mean(b) if b else None,unconditional_accuracy=mean(a) if a else None,
                support_if_win_brier=mean(win) if win else None,support_if_loss_brier=mean(loss) if loss else None)

def summarize(rows):
    a=replay(rows);m=metrics(tape(rows))
    if any(round(m[q],5)!=a[q] for q in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
    return dict(replay=a,concentration=m,quality=quality(rows),diagnostic=diagnostic(rows),leave_one_day_out=[
        min(a['pnl']-v for v in a['daily_net'].values()),max(a['pnl']-v for v in a['daily_net'].values())])

def run(root,july_manifest,july_lighter,aug_lighter,july_report,aug_report):
    j_exp,_=load_explicit(july_manifest,JULY_EXPLICIT_SHA);j_light=load_lighter(july_lighter);j_orig,j_ev=load_markets(root)
    j_match=[r for r in j_orig if r[1]['close'] in j_exp and r[1]['close'] in j_light]
    a_light=validate_lighter(checked(aug_lighter,LIGHTER_FEATURE_SHA));a_orig,a_ev=load_august(root)
    a_match=[r for r in a_orig if r['close'] in a_light]
    j_ref=checked(july_report,JULY_REPORT_SHA);a_ref=checked(aug_report,AUG_REPORT_SHA)
    if len(j_match)!=j_ref['matched'] or len(a_match)!=a_ref['matched']:raise ValueError('Matched cohort discrepancy')
    cohorts=[
        ('july',j_match,j_ev,j_exp,extend,eligible,days,lambda r:r[1]['close'],[f'2026-07-{d:02d}' for d in range(8,21)],j_ref,'explicit'),
        ('august',a_match,a_ev,a_light,extend_august,eligible_single,count_days,lambda r:r['close'],august_calendar()[7:],a_ref,'external')]
    out=dict(scope='Fixed earlier-only reverse probability factorization on historical print support proxies; no actual fills/orders or independent holdout.',
             july_report_sha=JULY_REPORT_SHA,august_report_sha=AUG_REPORT_SHA,results={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for tag,rows,ev,feat,extend_row,ready,day_count,close,calendar_days,reference,external in cohorts:
        out['results'][tag]={}
        for kind in FEE:
            baseline={k:[] for k in ('base',external)};rev={k:[] for k in baseline};allbase={k:[] for k in baseline};cov={}
            for day in calendar_days:
                t=ts(day);tr=[r for r in rows if ready(r,t)];ta=[r for r in rows if t<=close(r)<t+86400]
                if not qualified_day(len(tr),day_count(tr),len(ta)):continue
                fixed={};models={}
                for k,n,f in (('base',8,None),(external,14,feat)):
                    train=[r for p in tr if (r:=extend_row(p,ev,f,kind))['options']];target=[extend_row(p,ev,f,kind) for p in ta]
                    fixed[k]=probabilities(target,fit(train,n));allbase[k].extend(fixed[k])
                    models[k]=(target,fit_reverse(train,n))
                ok=all(m is not None for _,m in models.values());cov[day]=dict(train=len(tr),target=len(ta),qualified=ok)
                if not ok:continue
                for k in baseline:
                    target,m=models[k];baseline[k].extend(fixed[k]);rev[k].extend(predict_reverse(target,m))
            for k,b in allbase.items():
                if json.loads(json.dumps(replay(b)))!=reference['results'][kind][k]['replay']:raise ValueError('Exact original comparator reproduction failed')
            qualified=sum(v['qualified'] for v in cov.values())
            block=dict(coverage=cov,qualified_days=qualified,matched=len(baseline['base']),results={});out['results'][tag][kind]=block
            if qualified<7 or len(baseline['base'])<500:
                block['qualification']='INSUFFICIENT_MATCHED_SUPPORT_STATES';continue
            for k,b in baseline.items():
                r=rev[k]
                block['results'][k]=dict(factorized=summarize(b),reverse=summarize(r),unconditional=additional_quality(r),paired=paired(b,r))
            print(tag,kind,{k:{z:(v[z]['replay']['supported'],v[z]['replay']['wins'],v[z]['replay']['pnl']) for z in ('factorized','reverse')} for k,v in block['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','july-source-grid-manifest','july-lighter-features','august-lighter-features','july-report','august-report','output'):
        p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,a.july_source_grid_manifest,a.july_lighter_features,a.august_lighter_features,a.july_report,a.august_report)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
