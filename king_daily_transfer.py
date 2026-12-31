"""M104: fixed causal daily expanding model refit research."""
from pathlib import Path
import argparse,json
from king_transfer import auxiliary,add_horizon,fit_transfer
from king_transfer_prior import fit_stage,predict_rows
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_debit_cap import resized,replay
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities,quality,diagnostic
from king_common_dynamics import paired
from king_debit_attribution import tape,metrics

def day_split(orig,t):
    return [x for x in orig if eligible(x,t)],[x for x in orig if t<=x[0]['close']<t+86400]

def score_days(root):
    aux,coverage=auxiliary(root)
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Fixed daily expanding adaptation on reused 240 supports, continuous paper proxy ledger; no independent holdout, actual fills or orders.',auxiliary=len(aux),coverage=coverage,daily_coverage={},results={},quality={},diagnostic={},concentration={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    pred={'base':[],'pooled':[],'prior':[]}
    for day in range(8,21):
        lo=f'2026-07-{day:02d}';t=ts(lo);tr0,ta0=day_split(orig,t)
        if len(tr0)<500 or days(tr0)<7:raise ValueError('Insufficient earlier population')
        tr=[resized(x[1],ev[x[1]['close']],'centicent') for x in tr0];tr=[x for x in tr if x['options']]
        ta=[resized(x[1],ev[x[1]['close']],'centicent') for x in ta0]
        base=probabilities(ta,fit_fixed(tr));pooled=probabilities([add_horizon(x,240) for x in ta],fit_transfer(aux,[add_horizon(x,240) for x in tr]))
        prior=predict_rows(ta,[fit_stage(aux,tr,c) for c in (False,True)])
        out['daily_coverage'][lo]=dict(train=len(tr),matched=len(ta))
        for k,rows in (('base',base),('pooled',pooled),('prior',prior)):pred[k].extend(rows)
        print(lo,len(tr),len(ta),flush=True)
    return out,pred

def summarize(out,pred):
    for k,rr in pred.items():
        r=replay(rr);t=metrics(tape(rr))
        if any(round(t[z],5)!=r[z] for z in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
        out['results'][k]=r;out['quality'][k]=quality(rr);out['diagnostic'][k]=diagnostic(rr);out['concentration'][k]=dict(overall=t,leave_one_day_out=[min(r['pnl']-v for v in r['daily_net'].values()),max(r['pnl']-v for v in r['daily_net'].values())])
    out['paired']=dict(base_vs_prior=paired(pred['base'],pred['prior']),pooled_vs_prior=paired(pred['pooled'],pred['prior']))
    print({k:{z:r[z] for z in ('intents','supported','wins','pnl','spent','drawdown','expected')} for k,r in out['results'].items()},out['concentration']['prior'],flush=True)
    return out
def run(root):
    return summarize(*score_days(root))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external report path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
