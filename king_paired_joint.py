"""M75: fixed two-checkpoint acquisition-conditioned value research."""
import argparse,json,math
from pathlib import Path
from collections import defaultdict
from king_paired_depth import decode_pair
from king_checkpoint_replay import SOURCE_SHA,HORIZONS,MODES
from king_quote_calibration import checked
from king_fresh_depth import fresh_design
from king_joint_depth import side_features,supported,probabilities,quality,diagnostic,choose_fixed
from king_pooled_joint import fit_fixed

def parse(pair):
    checked_pair=decode_pair(pair);out=[]
    for item,h,b in zip(pair,HORIZONS,checked_pair):
        r=item['row'];f=r['full'];sigma=item['sigma'];base=fresh_design(r,item['stale']);row=b['row'];ev=b['evidence']
        if not math.isfinite(sigma) or sigma<0 or not math.isclose(sigma,f[15],rel_tol=1e-8,abs_tol=1e-12):raise ValueError('Incompatible normalized volatility')
        opts=[]
        for side,last in ev['last'].items():
            o=side_features(base,[0.]*4,f[14]*math.sqrt(480/h),sigma,f[8],f[12],side,float(last))
            if o:opts.append(dict(o,x=o['x'][:8],supported=supported(ev,side,o['price']),won=int((side=='yes')==bool(r['y']))))
        out.append(dict(close=row.close.timestamp(),receipt=row.receipt.timestamp(),at=row.checkpoint.timestamp(),options=opts))
    return (checked_pair[0]['row'].ticker,checked_pair[0]['part'],out)

def replay_pairs(pairs,indices):
    if indices not in MODES.values():raise ValueError('Unsupported checkpoint policy')
    balance=peak=2000.;available=-math.inf;previous=-math.inf;intents=filled=wins=0;spent=dd=expected=0.;daily=defaultdict(float);by=defaultdict(int)
    for pair in pairs:
        if (len(pair)!=2 or pair[0]['close']!=pair[1]['close'] or pair[0]['receipt']!=pair[1]['receipt']
            or not previous<pair[0]['close']<pair[0]['receipt']
            or any(not all(math.isfinite(r[k]) for k in ('at','close','receipt')) or r['close']-r['at']!=h for r,h in zip(pair,HORIZONS))):
            raise ValueError('Invalid paired market')
        previous=pair[0]['close']
        daily[int(pair[0]['close']//86400)]+=0.
        for i in indices:
            r=pair[i]
            if r['at']<=available:continue
            x=choose_fixed(r['options'],balance)
            if not x:continue
            intents+=1;by[HORIZONS[i]]+=1;expected+=x['qty']*x['edge']
            if x['supported']:
                filled+=1;wins+=x['won'];spent+=x['qty']*x['cost'];net=x['qty']*(x['won']-x['cost']);balance+=net;daily[int(r['close']//86400)]+=net
                peak=max(peak,balance);dd=max(dd,peak-balance);available=r['receipt']
            break
    return dict(markets=len(pairs),intents=intents,supported=filled,wins=wins,pnl=round(balance-2000,4),expected=round(expected,4),spent=round(spent,4),drawdown=round(dd,4),positive_days=sum(a>0 for a in daily.values()),daily_net=dict(daily),intents_by_horizon=dict(by))

def run(root):
    bundle=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if bundle['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected archive policy')
    items=[parse(v) for _,day in sorted(bundle['days'].items()) for v in day['data']]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    parts=defaultdict(list);coverage=defaultdict(lambda:dict(markets=0,matched=0))
    for _,p,pair in sorted(items,key=lambda x:x[2][0]['close']):
        if p is None:continue
        coverage[p]['markets']+=1
        if not all(x['options'] for x in pair):continue
        coverage[p]['matched']+=1;parts[p].append(pair)
    for p in ('train','validation','later'):
        coverage[p]['days']=len({int(x[0]['close']//86400) for x in parts[p]})
    mins={'train':(500,5),'validation':(200,4),'later':(400,5)}
    out=dict(scope='Fixed acquisition-conditioned two-checkpoint replay on reused historical print supports; no independent holdout, actual fills or orders.',coverage=dict(coverage),results={},quality={},diagnostic={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    if any(coverage[p]['matched']<n or coverage[p]['days']<d for p,(n,d) in mins.items()):return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    m=[fit_fixed([x[i] for x in parts['train']]) for i in (0,1)]
    for p in ('validation','later'):
        a,b=[probabilities([x[i] for x in parts[p]],m[i]) for i in (0,1)];pairs=list(zip(a,b))
        out['results'][p]={k:replay_pairs(pairs,ix) for k,ix in MODES.items()}
        out['quality'][p]={str(h):quality(v) for h,v in zip(HORIZONS,(a,b))}
        out['diagnostic'][p]={str(h):diagnostic(v) for h,v in zip(HORIZONS,(a,b))}
        print(p,coverage[p],{k:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected','intents_by_horizon')} for k,v in out['results'][p].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():
        raise ValueError('Use a new private external output path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
