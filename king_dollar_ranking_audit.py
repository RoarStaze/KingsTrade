"""M127: descriptive ranking attribution on previously scored historical proxy opportunities."""
import argparse,json,math
from collections import defaultdict
from pathlib import Path
from king_debit_cap import FEE,choose,replay
from king_debit_attribution import metrics
from king_daily_micro_context import qualified_day
from king_paired_walkforward import ts,eligible,days
from king_aug_micro_context import eligible_single,count_days
from king_joint_depth import probabilities
from king_common_dynamics import fit
from king_quote_calibration import checked
from king_explicit_micro_compare import load_explicit,load_lighter,load_markets,extend
from king_aug_explicit_compare import (load_august,validate_lighter,extend_august,LIGHTER_FEATURE_SHA,
                                       JULY_EXPLICIT_SHA,august_calendar)
JULY_REPORT_SHA='26d57b3a47eafc10056c8992219a8d252c0aedafd2bbdd9d1fd7d0403e9dffc4'
AUG_REPORT_SHA='fc06ef98d576c8f840770901ba2911bca8a0f8a98266a0eb23f2fa514054636c'

def picks(options,balance):
    candidates=[x for o in options if (x:=choose([o],balance)) is not None]
    unit=max(candidates,key=lambda o:(o['edge'],o['side']),default=None)
    dollar=max(candidates,key=lambda o:(o['edge']*o['qty'],o['side']),default=None)
    return unit,dollar,len(candidates)

def ledger(rows,dollars):
    balance=peak=2000.;available=-math.inf;intents=supports=wins=0
    spent=dd=expected=qty=maxdebit=0.;daily=defaultdict(float);events=[]
    dual=diff=0
    for r in rows:
        daily[int(r['close']//86400)]+=0.
        if r['at']<=available:continue
        unit,dollar,count=picks(r['options'],balance)
        dual+=int(count>1)
        diff+=int(unit is not None and dollar is not None and unit['side']!=dollar['side'])
        a=dollar if dollars else unit
        if a is None:continue
        q,p,s,c=a['qty'],a['p'],a['s'],a['cost'];sup=int(a['supported']);won=a['won']
        net=q*sup*won-sup*a['debit'];e=q*a['edge'];support_effect=q*(sup-s)*(p-c);win_effect=q*sup*(won-p)
        if not math.isclose(net-e,support_effect+win_effect,abs_tol=1e-8):raise ValueError('Attribution mismatch')
        events.append(dict(day=int(r['close']//86400),side=a['side'],price=a['price'],qty=q,supported=sup,won=won,net=net,expected=e,spent=sup*a['debit'],support_effect=support_effect,win_effect=win_effect))
        intents+=1;expected+=e;maxdebit=max(maxdebit,a['debit'])
        if sup:
            supports+=1;wins+=won;spent+=a['debit'];qty+=q;balance+=net;daily[int(r['close']//86400)]+=net
            peak=max(peak,balance);dd=max(dd,peak-balance);available=r['receipt']
    a=dict(markets=len(rows),intents=intents,supported=supports,wins=wins,pnl=round(balance-2000,5),spent=round(spent,5),expected=round(expected,5),drawdown=round(dd,5),supported_quantity=round(qty,5),max_proposed_debit=maxdebit,positive_days=sum(x>0 for x in daily.values()),daily_net=dict(daily))
    return dict(replay=a,dual_eligible=dual,rank_disagreements=diff,concentration=metrics(events))

def compare(pred,reference):
    o={}
    for tag,rows in pred.items():
        a=ledger(rows,False);b=ledger(rows,True);ref=reference[tag]['replay']
        if a['replay']!=replay(rows) or json.loads(json.dumps(a['replay']))!=ref:
            raise ValueError('Frozen prior replay mismatch')
        o[tag]=dict(unit=a,dollar=b,delta=b['replay']['pnl']-a['replay']['pnl'])
    return o

def run(root,july_manifest,july_lighter,aug_lighter,july_report,aug_report):
    j_exp,_=load_explicit(july_manifest,JULY_EXPLICIT_SHA);j_light=load_lighter(july_lighter)
    j_orig,j_ev=load_markets(root);j_match=[r for r in j_orig if r[1]['close'] in j_exp and r[1]['close'] in j_light]
    a_light=validate_lighter(checked(aug_lighter,LIGHTER_FEATURE_SHA))
    a_orig,a_ev=load_august(root);a_match=[r for r in a_orig if r['close'] in a_light]
    j_ref=checked(july_report,JULY_REPORT_SHA);a_ref=checked(aug_report,AUG_REPORT_SHA)
    if len(j_match)!=j_ref['matched'] or len(a_match)!=a_ref['matched']:raise ValueError('Matched cohort discrepancy')
    out=dict(scope='Frozen daily historical economic rank attribution only; no order placement, promotion, fills, or independent holdout.',
             july_report_sha=JULY_REPORT_SHA,august_report_sha=AUG_REPORT_SHA,results={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for kind in FEE:
        j_pred={k:[] for k in ('base','lighter','explicit')};a_pred={k:[] for k in ('base','external')}
        for dd in range(8,21):
            cut=ts(f'2026-07-{dd:02d}');train=[p for p in j_match if eligible(p,cut)];target=[p for p in j_match if cut<=p[0]['close']<cut+86400]
            if not qualified_day(len(train),days(train),len(target)):continue
            for k,f,n in (('base',None,8),('lighter',j_light,14),('explicit',j_exp,14)):
                tr=[r for p in train if (r:=extend(p,j_ev,f,kind))['options']];ta=[extend(p,j_ev,f,kind) for p in target]
                j_pred[k].extend(probabilities(ta,fit(tr,n)))
        for day in august_calendar()[7:]:
            cut=ts(day);train=[r for r in a_match if eligible_single(r,cut)];target=[r for r in a_match if cut<=r['close']<cut+86400]
            if not qualified_day(len(train),count_days(train),len(target)):continue
            for k,f,n in (('base',None,8),('external',a_light,14)):
                tr=[r for p in train if (r:=extend_august(p,a_ev,f,kind))['options']];ta=[extend_august(p,a_ev,f,kind) for p in target]
                a_pred[k].extend(probabilities(ta,fit(tr,n)))
        out['results'][kind]=dict(july=compare(j_pred,j_ref['results'][kind]),august=compare(a_pred,a_ref['results'][kind]))
        print(kind,{tag:{k:(v['unit']['dual_eligible'],v['unit']['rank_disagreements'],v['unit']['replay']['pnl'],v['dollar']['replay']['pnl']) for k,v in rs.items()} for tag,rs in out['results'][kind].items()},flush=True)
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
