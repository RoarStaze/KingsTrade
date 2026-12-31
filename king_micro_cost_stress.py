"""M117: frozen tape incremental execution-friction sensitivity on two calendars."""
import argparse,json,math
from pathlib import Path
from king_daily_micro_context import load as july_load,qualified_day
from king_aug_micro_context import load as aug_load,eligible_single,count_days
from king_paired_walkforward import eligible,days,ts
from king_debit_cap import FEE,resized,replay
from king_common_dynamics import fit
from king_joint_depth import probabilities
from king_debit_attribution import tape,metrics
from king_quote_calibration import checked
REPORTS={'july':'be58a23fd49c6a8f82672f481b3961dc485bd13f28ee98e86f49e66b2e7c800a','aug':'fc06ef98d576c8f840770901ba2911bca8a0f8a98266a0eb23f2fa514054636c'}
FRICTION=(0.,.01,.03,.05)

def stress(events,calendar,friction):
    if not math.isfinite(friction) or friction<0:raise ValueError('Invalid friction')
    if not calendar:raise ValueError('Missing calendar')
    daily={d:0. for d in calendar};net=peak=dd=additional=spent=qty=0.;wins=[]
    for e in events:
        if e['day'] not in daily or e['supported'] not in (0,1) or not math.isfinite(e['qty']) or e['qty']<=0:raise ValueError('Invalid tape')
        charge=e['supported']*e['qty']*friction;v=e['net']-charge
        net+=v;daily[e['day']]+=v;additional+=charge;qty+=e['qty']*e['supported'];spent+=e['spent']+charge
        peak=max(peak,net);dd=max(dd,peak-net)
        if v>0:wins.append(v)
    return dict(pnl=net,drawdown=dd,additional_cost=additional,spent=spent,supported_quantity=qty,positive_days=sum(v>0 for v in daily.values()),biggest_win=max(wins,default=0.),net_without_biggest_win=net-max(wins,default=0.),leave_one_day_out=[min(net-v for v in daily.values()),max(net-v for v in daily.values())])

def predicted(rows,source,ev,feat,kind):
    def extend(p):
        r=p[1] if source=='july' else p;a=resized(r,ev[r['close']],kind)
        a['options']=[dict(o,x=o['x']+[z*(1 if o['side']=='yes' else -1) for z in feat[a['close']]]) for o in a['options']]
        return a
    pred={k:[] for k in ('base','external')}
    close=lambda p:p[0]['close'] if source=='july' else p['close']
    eligible_fn=eligible if source=='july' else eligible_single
    ndays=days if source=='july' else count_days
    month,end=(7,21) if source=='july' else (8,23)
    for day in range(8,end):
        t=ts(f'2026-{month:02d}-{day:02d}');training=[p for p in rows if eligible_fn(p,t)];target=[p for p in rows if t<=close(p)<t+86400]
        if not qualified_day(len(training),ndays(training),len(target)):continue
        tr=[r for p in training if (r:=extend(p))['options']];ta=[extend(p) for p in target]
        for k,n in (('base',8),('external',14)):pred[k].extend(probabilities(ta,fit(tr,n)))
    return pred

def run(root,jm,ji,jr,am,ams,ai,ais,ar):
    _,_,_,_,je,jrows,jf=july_load(root,jm,ji)
    _,_,ae,arows,af=aug_load(root,am,ams,ai,ais)
    out=dict(scope='Frozen incremental cost stress on identical existing historical public-print-support tapes, additional hypothetical charges may exceed original debit cap; not actual execution, orders, or independent holdout.',calendars={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for label,rows,ev,feat,report in (('july',jrows,je,jf,jr),('aug',arows,ae,af,ar)):
        ref=checked(report,REPORTS[label]);out['calendars'][label]={}
        for kind in FEE:
            pred=predicted(rows,label,ev,feat,kind);o={};out['calendars'][label][kind]=o
            for k,r in pred.items():
                old=ref['results'][kind][k]['replay'];x=replay(r)
                if json.loads(json.dumps(x))!=old:raise ValueError('Original replay mismatch')
                events=tape(r);m=metrics(events);cal=sorted({int(z['close']//86400) for z in r})
                s={str(f):stress(events,cal,f) for f in FRICTION}
                zero=s['0.0']
                if any(round(zero[q],5)!=x[q] for q in ('pnl','drawdown','spent','supported_quantity')):raise ValueError('Stress zero mismatch')
                o[k]=dict(break_even_extra_cost=m['pnl']/m['quantity'] if m['quantity'] and m['pnl']>0 else None,stress=s)
            print(label,kind,{k:[round(v['stress'][str(f)]['pnl'],5) for f in FRICTION] for k,v in o.items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','july-manifest','july-identity','july-report','aug-manifest','aug-identity','aug-report','output'):p.add_argument('--'+k,required=True,type=Path)
    for k in ('aug-sha256','aug-identity-sha256'):p.add_argument('--'+k,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external output required')
    r=run(a.archive_root,a.july_manifest,a.july_identity,a.july_report,a.aug_manifest,a.aug_sha256,a.aug_identity,a.aug_identity_sha256,a.aug_report)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
