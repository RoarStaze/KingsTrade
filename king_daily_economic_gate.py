"""M124: fixed earlier shadow-economics gate on later-calendar daily value models."""
import argparse,json
from pathlib import Path
from datetime import date,timedelta
from king_frozen_micro_context import TARGETS,load_block,extend,disjoint
from king_aug_micro_context import load as load_aug,eligible_single,count_days
from king_daily_micro_context import qualified_day
from king_paired_walkforward import ts
from king_common_dynamics import fit
from king_debit_cap import FEE,replay
from king_joint_depth import probabilities
from king_debit_attribution import tape
from king_micro_cost_stress import stress
from king_quote_calibration import checked
AUG_SHA='fc06ef98d576c8f840770901ba2911bca8a0f8a98266a0eb23f2fa514054636c'
LATER_SHA='96e1468f9d6a12e13b31fcaf57812207d3ca4af8dc67f2019098a5a94bc4cf65'

def qualify(events,calendar,prior_days):
    support=sum(e['supported'] for e in events)
    o=dict(earlier_days=prior_days,earlier_supported=support,qualified=False,stressed_net=None,net_without_largest=None,min_leave_day=None)
    if prior_days<5 or support<10:return o
    x=stress(events,calendar,.01)
    o.update(stressed_net=x['pnl'],net_without_largest=x['net_without_biggest_win'],min_leave_day=x['leave_one_day_out'][0],qualified=x['net_without_biggest_win']>0 and x['leave_one_day_out'][0]>0)
    return o

def run(root,inputs,aug,later):
    _,_,ev,matched,feat=load_aug(root,*inputs['train'])
    allrows=list(matched);blocks={'early':matched}
    for tag,spec in TARGETS.items():
        _,_,e,m,f=load_block(root,*inputs[tag],spec)
        disjoint(allrows,m);allrows.extend(m);ev.update(e);feat.update(f);blocks[tag]=m
    allrows.sort(key=lambda r:r['close'])
    out=dict(scope='Fixed past-shadow economic gate on previously studied 480-second calendars; no actual fills, orders or independent holdout.',coverage={},results={},daily_gate={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for kind in FEE:
        history={k:[] for k in ('base','external')};out['results'][kind]={};out['daily_gate'][kind]={}
        for tag,matched in blocks.items():
            lo,hi=('2026-08-08','2026-08-23') if tag=='early' else TARGETS[tag][2:4]
            a,b=date.fromisoformat(lo),date.fromisoformat(hi)
            pred={k:[] for k in history};gated={k:[] for k in history}
            for j in range((b-a).days):
                day=(a+timedelta(days=j)).isoformat();t=ts(day)
                train=[r for r in allrows if eligible_single(r,t)];target=[r for r in matched if t<=r['close']<t+86400]
                if not qualified_day(len(train),count_days(train),len(target)):continue
                tr=[x for r in train if (x:=extend(r,ev,feat,kind))['options']];ta=[extend(r,ev,feat,kind) for r in target]
                out['daily_gate'][kind][day]={}
                for k,n in (('base',8),('external',14)):
                    prior=[r for r in history[k] if t-14*86400<=r['close']<t and r['receipt']<t-1800]
                    cal=sorted({int(r['close']//86400) for r in prior})
                    q=qualify(tape(prior),cal,len(cal));out['daily_gate'][kind][day][k]=q
                    cur=probabilities(ta,fit(tr,n));pred[k].extend(cur);history[k].extend(cur)
                    gated[k].extend(cur if q['qualified'] else [dict(r,options=[]) for r in cur])
            r={}
            ref=aug['results'][kind] if tag=='early' else later['blocks'][tag]['results'][kind]
            for k in pred:
                a=replay(pred[k]);b=replay(gated[k])
                if json.loads(json.dumps(a))!=ref[k]['replay']:raise ValueError('Exact earlier daily comparator mismatch')
                r[k]=dict(ungated=a,gated=b)
            out['results'][kind][tag]=r
            print(kind,tag,{k:{z:v[z]['pnl'] for z in ('ungated','gated')} for k,v in r.items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','input-manifest','aug-report','later-report','output'):p.add_argument('--'+k,required=True,type=Path)
    p.add_argument('--input-manifest-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    d=checked(a.input_manifest,a.input_manifest_sha256)
    if set(d)!=set(['train',*TARGETS]):raise ValueError('Unexpected blocks')
    args={k:(a.input_manifest.parent/v['manifest'],v['manifest_sha'],a.input_manifest.parent/v['identity'],v['identity_sha']) for k,v in d.items()}
    r=run(a.archive_root,args,checked(a.aug_report,AUG_SHA),checked(a.later_report,LATER_SHA))
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
