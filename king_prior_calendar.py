"""M103: fixed auxiliary coefficient-prior alternate static calendar."""
from pathlib import Path
import argparse,json,hashlib
from king_transfer_prior import run as prior_run,fit_stage,predict_rows
from king_transfer import auxiliary,add_horizon,fit_transfer
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_paired_calendar import ALT_FIT,ALT_CAL,ALT_BLOCKS
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_debit_cap import resized,replay
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities,quality,diagnostic
from king_common_dynamics import paired
from king_debit_attribution import tape,metrics

def verify_prior(old,new):
    if any(k not in new or new[k]!=v for k,v in old.items()):raise ValueError('Original reproduction mismatch')

def run(root,path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!='0480aa461113651645fab990954ecdd2b8694e7f67a40bb49d0d40cbb5316bbc':raise ValueError('Prior digest mismatch')
    prev=json.loads(json.dumps(prior_run(root)));old=json.loads(path.read_text())
    verify_prior(old,prev)
    aux,coverage=auxiliary(root)
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Fixed coefficient-prior on alternative reused overlapping July static calendars, no actual fills/orders or independent holdout.',auxiliary=len(aux),coverage=coverage,calendars={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for name,fit_cut,blocks in (('original','2026-07-08',(('2026-07-12','2026-07-16'),('2026-07-16','2026-07-21'))),('alternate',ALT_FIT,ALT_BLOCKS)):
        a=ts(fit_cut);tr0=[x for x in orig if eligible(x,a)]
        if len(tr0)<500 or days(tr0)<7:raise ValueError('Insufficient earlier training')
        tr=[resized(x[1],ev[x[1]['close']],'centicent') for x in tr0];tr=[x for x in tr if x['options']]
        base=fit_fixed(tr);pool=fit_transfer(aux,[add_horizon(x,240) for x in tr]);pr=[fit_stage(aux,tr,c) for c in (False,True)]
        v=dict(fit=len(tr),blocks={});out['calendars'][name]=v
        for lo,hi in blocks:
            target=[resized(x[1],ev[x[1]['close']],'centicent') for x in orig if ts(lo)<=x[0]['close']<ts(hi)]
            a=probabilities(target,base);b=probabilities([add_horizon(x,240) for x in target],pool);c=predict_rows(target,pr)
            o=dict(markets=len(target),results={},quality={},diagnostic={},concentration={},paired=dict(base_vs_prior=paired(a,c),pooled_vs_prior=paired(b,c)))
            for k,rr in (('base',a),('pooled',b),('prior',c)):
                r=replay(rr);t=metrics(tape(rr))
                if any(round(t[z],5)!=r[z] for z in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
                totals=[r['pnl']-q for q in r['daily_net'].values()]
                o['results'][k]=r;o['quality'][k]=quality(rr);o['diagnostic'][k]=diagnostic(rr);o['concentration'][k]=dict(overall=t,leave_one_day_out=[min(totals),max(totals)])
            v['blocks'][lo]=o
            print(name,lo,{k:{z:r[z] for z in ('intents','supported','wins','pnl','spent','drawdown','expected')} for k,r in o['results'].items()},o['concentration']['prior'],flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive-root','prior-report','output'):p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external report path')
    report=run(a.archive_root,a.prior_report)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
