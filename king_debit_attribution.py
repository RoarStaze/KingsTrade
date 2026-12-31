"""M91: fixed ten-cent debit-cap concentration attribution."""
import argparse,math,json,hashlib
from pathlib import Path
from collections import defaultdict
from king_debit_cap import run as prior,resized,choose
from king_paired_joint import parse
from king_paired_walkforward import eligible,ts
from king_paired_calendar import ALT_FIT,ALT_CAL,ALT_BLOCKS
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_paired_calibration import positive_supported,correction,adjusted
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities
from king_paired_attribution import group,EDGES

def tape(rows):
    balance=2000.;available=-math.inf;out=[]
    for r in rows:
        if r['at']<=available:continue
        a=choose(r['options'],balance)
        if a is None:continue
        q,p,s,c=a['qty'],a['p'],a['s'],a['cost'];sup=int(a['supported']);won=a['won']
        net=q*sup*won-sup*a['debit'];expected=q*s*(p-c);support_effect=q*(sup-s)*(p-c);win_effect=q*sup*(won-p)
        if not math.isclose(net-expected,support_effect+win_effect,abs_tol=1e-8):raise ValueError('Attribution mismatch')
        out.append(dict(day=int(r['close']//86400),side=a['side'],price=a['price'],qty=q,supported=sup,won=won,net=net,expected=expected,spent=sup*a['debit'],support_effect=support_effect,win_effect=win_effect))
        if sup:balance+=net;available=r['receipt']
    return out

def metrics(events):
    pos=[x['net'] for x in events if x['net']>0]
    total=sum(x['net'] for x in events);gross=sum(pos)
    return dict(intents=len(events),supported=sum(x['supported'] for x in events),wins=sum(x['supported']*x['won'] for x in events),quantity=sum(x['qty']*x['supported'] for x in events),pnl=total,spent=sum(x['spent'] for x in events),expected=sum(x['expected'] for x in events),support_effect=sum(x['support_effect'] for x in events),win_effect=sum(x['win_effect'] for x in events),biggest_win=max(pos,default=0.),gross_positive=gross,largest_win_share=max(pos,default=0.)/gross if gross else None,net_without_biggest_win=total-max(pos,default=0.),leave_one_win_out_range=[min(total-v for v in pos),max(total-v for v in pos)] if pos else None)
def run(root,path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!='c06c341395edd6da2fc0b139358226ea679c7cb1d05ea7a365473b0861e24984':raise ValueError('Prior digest mismatch')
    old=json.loads(path.read_text())
    if json.loads(json.dumps(prior(root)))!=old:raise ValueError('Prior exact reproduction mismatch')
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Frozen historical ten-cent cap concentration attribution; no independent holdout, actual fills or orders.',calendars={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for name,fit_cut,cal_cut,blocks in (('original','2026-07-08','2026-07-12',(('2026-07-12','2026-07-16'),('2026-07-16','2026-07-21'))),('alternate',ALT_FIT,ALT_CAL,ALT_BLOCKS)):
        a,b=ts(fit_cut),ts(cal_cut);train=[x for x in orig if eligible(x,a)];cal=[x for x in orig if a<=x[0]['close']<b and eligible(x,b)]
        tr=[resized(x[1],ev[x[1]['close']],'centicent') for x in train];tr=[x for x in tr if x['options']];ca=[resized(x[1],ev[x[1]['close']],'centicent') for x in cal]
        m=fit_fixed(tr);shift=correction(positive_supported(probabilities(ca,m)));ref=old['calendars'][name]['centicent']
        if shift!=ref['intercept']:raise ValueError('Original shift mismatch')
        out['calendars'][name]={}
        for lo,hi in blocks:
            target=[resized(x[1],ev[x[1]['close']],'centicent') for x in orig if ts(lo)<=x[0]['close']<ts(hi)]
            r=probabilities(target,m);c=adjusted(r,shift);out['calendars'][name][lo]={}
            for tag,scored in (('baseline',r),('corrected',c)):
                events=tape(scored);t=metrics(events);o=ref['blocks'][lo]['results'][tag]
                if any(round(t[k],5)!=o[k] for k in ('intents','supported','wins','pnl','spent','expected')) or round(t['quantity'],5)!=o['supported_quantity']:raise ValueError('Original tape mismatch')
                p=defaultdict(list);daily={int(x['close']//86400):0. for x in target}
                for x in events:p[group(x['price'])].append(x);daily[x['day']]+=x['net']
                vals=[t['pnl']-v for v in daily.values()]
                out['calendars'][name][lo][tag]=dict(overall=t,price={f'{a:.1f}-{b:.1f}':metrics(p[f'{a:.1f}-{b:.1f}']) for a,b in zip(EDGES,EDGES[1:])},daily=daily,leave_one_day_out=[min(vals),max(vals)])
                print(name,lo,tag,t,flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive-root','prior-report','output'):p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.archive_root,a.prior_report)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
