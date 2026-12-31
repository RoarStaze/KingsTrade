"""M108: daily causal two-checkpoint, fixed ten-cent debit policy replay."""
import argparse,math,json
from collections import defaultdict
from pathlib import Path
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_checkpoint_replay import SOURCE_SHA,HORIZONS,MODES
from king_quote_calibration import checked
from king_debit_cap import FEE,resized,choose,replay
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities,quality,diagnostic

M104_SHA='5fdf0da40baa8b648d3b7d242a5de257005c2f4bc7a3c141c1c84af82e454462'

def replay_daily(pairs,indices):
    if indices not in MODES.values():raise ValueError('Unsupported checkpoint policy')
    balance=peak=2000.;available=previous=-math.inf;intents=supports=wins=0
    spent=dd=expected=qty=maxdebit=0.;daily=defaultdict(float);by=defaultdict(int);win_net=[]
    for pair in pairs:
        if len(pair)!=2 or pair[0]['close']!=pair[1]['close'] or pair[0]['receipt']!=pair[1]['receipt'] or not previous<pair[0]['close']<pair[0]['receipt'] or any(not all(math.isfinite(r[k]) for k in ('at','close','receipt')) or r['close']-r['at']!=h for r,h in zip(pair,HORIZONS)):
            raise ValueError('Invalid paired market')
        previous=pair[0]['close'];d=int(previous//86400);daily[d]+=0.
        for i in indices:
            r=pair[i]
            if r['at']<=available:continue
            a=choose(r['options'],balance)
            if a is None:continue
            intents+=1;by[str(HORIZONS[i])]+=1;expected+=a['qty']*a['edge'];maxdebit=max(maxdebit,a['debit'])
            if a['supported']:
                supports+=1;wins+=a['won'];spent+=a['debit'];qty+=a['qty']
                net=a['qty']*a['won']-a['debit'];balance+=net;daily[d]+=net
                if net>0:win_net.append(net)
                peak=max(peak,balance);dd=max(dd,peak-balance);available=r['receipt']
            break
    total=balance-2000
    return dict(markets=len(pairs),intents=intents,supported=supports,wins=wins,pnl=round(total,5),spent=round(spent,5),expected=round(expected,5),drawdown=round(dd,5),supported_quantity=round(qty,5),max_proposed_debit=maxdebit,positive_days=sum(x>0 for x in daily.values()),daily_net=dict(daily),intents_by_horizon=dict(by),biggest_win=max(win_net,default=0.),net_without_biggest_win=total-max(win_net,default=0.),leave_one_day_out=[min((total-v for v in daily.values()),default=0.),max((total-v for v in daily.values()),default=0.)])

def run(root,prior):
    ref=checked(prior,M104_SHA)
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][0]['close']:[r['evidence'] for r in v] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Fixed daily two-checkpoint ten-cent all-inclusive budget on reused historical support proxies; no actual fills, independent holdout or orders.',daily_coverage={},results={},quality={},diagnostic={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for kind in FEE:
        pred=[[],[]]
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo)
            train=[p for p in orig if eligible(p,t)];target=[p for p in orig if t<=p[0]['close']<t+86400]
            if len(train)<500 or days(train)<7:raise ValueError('Insufficient earlier population')
            out['daily_coverage'][lo]=dict(training=len(train),matched=len(target))
            for i in (0,1):
                tr=[resized(p[i],ev[p[0]['close']][i],kind) for p in train];tr=[r for r in tr if r['options']]
                ta=[resized(p[i],ev[p[0]['close']][i],kind) for p in target]
                pred[i].extend(probabilities(ta,fit_fixed(tr)))
        pairs=list(zip(*pred));out['results'][kind]={k:replay_daily(pairs,idx) for k,idx in MODES.items()}
        late=replay(pred[1]);expected=replay_daily(pairs,(1,))
        if any(expected[k]!=v for k,v in late.items()):raise ValueError('Late-only replay mismatch')
        if kind=='centicent' and json.loads(json.dumps(late))!=ref['results']['base']:raise ValueError('M104 late base reproduction mismatch')
        out['quality'][kind]={str(h):quality(r) for h,r in zip(HORIZONS,pred)}
        out['diagnostic'][kind]={str(h):diagnostic(r) for h,r in zip(HORIZONS,pred)}
        print(kind,{k:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','net_without_biggest_win','leave_one_day_out','intents_by_horizon')} for k,v in out['results'][kind].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use new private external output')
    r=run(a.archive_root,a.prior_report)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
