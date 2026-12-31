"""M87: matched historical prior quote and fresh print acquisition proxy bridge."""
import argparse,math,json
from pathlib import Path
from collections import defaultdict
from statistics import mean
from king_paired_joint import parse
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_joint_depth import supported,probabilities,quality,replay_joint,diagnostic
from king_common_dynamics import fit
from paper import fee

def lagged_prices(stale,spread):
    if not all(math.isfinite(v) for v in (stale,spread)) or not 0<stale<1 or spread<0:raise ValueError('Invalid prior quote')
    bid=stale-spread/2;ask=stale+spread/2
    return (ask,1-bid) if 0<bid<=ask<1 else None

def make_pair(pair):
    ticker,part,rows=parse(pair);fresh=rows[1];item=pair[1];m=item['row']['market'];stale=item['stale'];ev=item['evidence']
    if len(m)!=5 or not 0<stale<1 or any(not math.isfinite(x) for x in m) or any(m[i]<0 for i in (1,3,4)):raise ValueError('Bad earlier quote path')
    z=math.log(max(.001,min(.999,stale))/(1-max(.001,min(.999,stale))))
    if abs(m[0]-z)>1e-8:raise ValueError('Prior midpoint mismatch')
    quotes=lagged_prices(stale,m[1])
    if quotes is None:return ticker,part,None
    fo=[];lo=[]
    for o in fresh['options']:
        side=o['side'];sgn=1 if side=='yes' else -1;raw=quotes[0] if side=='yes' else quotes[1];price=round(raw+.01,4)
        if not 0<price<1:continue
        cost=price+fee(10,price)/10
        if not 0<cost<1:continue
        fo.append(o);lo.append(dict(side=side,price=price,cost=cost,x=[sgn*z,sgn*m[2],m[1],m[3],m[4],cost],supported=supported(ev,side,price),won=o['won']))
    if not fo:return ticker,part,None
    return ticker,part,(dict(fresh,options=fo),dict(fresh,options=lo))
def price_diff(pairs):
    dx=[];support_diff=[]
    for a,b in pairs:
        dx.append(mean(y['price']-x['price'] for x,y in zip(a['options'],b['options'])))
        support_diff.append(mean(int(y['supported'])-int(x['supported']) for x,y in zip(a['options'],b['options'])))
    return dict(mean_lagged_minus_fresh_price=mean(dx),mean_support_rate_difference=mean(support_diff),markets=len(pairs))

def run(root):
    data=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if data['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    items=[make_pair(v) for day in data['days'].values() for v in day['data']]
    if len(items)!=1892 or len({x[0] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    parts=defaultdict(list);coverage=defaultdict(lambda:dict(markets=0,matched=0))
    for _,p,x in items:
        if p is None:continue
        coverage[p]['markets']+=1
        if x is None:continue
        coverage[p]['matched']+=1;parts[p].append(x)
    for p in parts:parts[p].sort(key=lambda x:x[0]['close']);coverage[p]['days']=len({int(x[0]['close']//86400) for x in parts[p]})
    out=dict(scope='Four-minute historical prior quote vs fresh trade price proxy on reused targets and future print support; no executable price, actual fill, independent holdout or orders.',coverage=dict(coverage),results={},quality={},diagnostic={},price_difference={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    if any(coverage[p]['matched']<n or coverage[p]['days']<d for p,n,d in (('train',500,7),('validation',200,4),('later',400,5))):return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    a=fit([x[0] for x in parts['train']],8);b=fit([x[1] for x in parts['train']],6)
    for p in ('validation','later'):
        x=probabilities([x[0] for x in parts[p]],a);y=probabilities([x[1] for x in parts[p]],b)
        out['results'][p]=dict(fresh=replay_joint(x),lagged=replay_joint(y));out['quality'][p]=dict(fresh=quality(x),lagged=quality(y));out['diagnostic'][p]=dict(fresh=diagnostic(x),lagged=diagnostic(y));out['price_difference'][p]=price_diff(parts[p])
        print(p,coverage[p],{k:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected')} for k,v in out['results'][p].items()},out['price_difference'][p],flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
