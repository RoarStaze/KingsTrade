"""M99: frozen multi-horizon transfer payoff concentration."""
from pathlib import Path
import argparse,json,hashlib
from collections import defaultdict
from king_transfer import run as prior,auxiliary,add_horizon,fit_transfer
from king_paired_joint import parse
from king_paired_walkforward import eligible,ts
from king_paired_calendar import ALT_FIT,ALT_CAL,ALT_BLOCKS
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_debit_cap import resized
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities
from king_paired_calibration import adjusted,correction,positive_supported
from king_debit_attribution import tape,metrics
from king_paired_attribution import group,EDGES
SHA='b4831c2fa8ab26204dd74e8576139b0d1abf4ee9070b0048712467301a23c807'
def verify_tape(t,v):
    if any(round(t[q],5)!=v[q] for q in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')

def without_day(total,daily):
    if not daily:raise ValueError('No market days')
    vals=[total-z for z in daily.values()]
    return [min(vals),max(vals)]

def run(root,p):
    if hashlib.sha256(p.read_bytes()).hexdigest()!=SHA:raise ValueError('Prior digest mismatch')
    ref=json.loads(p.read_text())
    if json.loads(json.dumps(prior(root)))!=ref:raise ValueError('Prior reproduction mismatch')
    aux,_=auxiliary(root)
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected archive')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Frozen prior transfer concentration attribution on overlapping historical outcomes; no actual orders, fills or independent holdout.',calendars={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for name,fit_cut,cal_cut,blocks in (('original','2026-07-08','2026-07-12',(('2026-07-12','2026-07-16'),('2026-07-16','2026-07-21'))),('alternate',ALT_FIT,ALT_CAL,ALT_BLOCKS)):
        a,b=ts(fit_cut),ts(cal_cut);tr=[resized(x[1],ev[x[1]['close']],'centicent') for x in orig if eligible(x,a)];tr=[x for x in tr if x['options']]
        ca=[resized(x[1],ev[x[1]['close']],'centicent') for x in orig if a<=x[0]['close']<b and eligible(x,b)]
        mods={'base':fit_fixed(tr),'transfer':fit_transfer(aux,[add_horizon(x,240) for x in tr])}
        data=lambda rr,k:rr if k=='base' else [add_horizon(x,240) for x in rr]
        shifts={k:correction(positive_supported(probabilities(data(ca,k),m))) for k,m in mods.items()}
        if shifts!=ref['calendars'][name]['intercepts']:raise ValueError('Original offsets mismatch')
        out['calendars'][name]={}
        for lo,hi in blocks:
            target=[resized(x[1],ev[x[1]['close']],'centicent') for x in orig if ts(lo)<=x[0]['close']<ts(hi)]
            pred={k:probabilities(data(target,k),m) for k,m in mods.items()}
            for k,s in shifts.items():
                if s is not None:pred[k+'_corrected']=adjusted(pred[k],s)
            out['calendars'][name][lo]={}
            for k,rs in pred.items():
                events=tape(rs);t=metrics(events);v=ref['calendars'][name]['blocks'][lo]['results'][k]
                verify_tape(t,v)
                p=defaultdict(list);daily={int(x['close']//86400):0. for x in target}
                for x in events:p[group(x['price'])].append(x);daily[x['day']]+=x['net']
                out['calendars'][name][lo][k]=dict(overall=t,price={f'{a:.1f}-{b:.1f}':metrics(p[f'{a:.1f}-{b:.1f}']) for a,b in zip(EDGES,EDGES[1:])},daily=daily,leave_one_day_out=without_day(t['pnl'],daily))
                print(name,lo,k,{q:t[q] for q in ('pnl','biggest_win','net_without_biggest_win','expected','support_effect','win_effect')},flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive-root','prior-report','output'):p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external report path')
    report=run(a.archive_root,a.prior_report)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
