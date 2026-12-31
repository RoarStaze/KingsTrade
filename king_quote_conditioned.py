"""M79: lagged minute quote acquisition-conditioned research proxy."""
import argparse,math,json
from pathlib import Path
from collections import defaultdict
from king_quote_calibration import checked,ROWS_SHA,QUOTES_SHA,CAL,TEST,CEILING,market_windows
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,quality,diagnostic
from king_paired_joint import replay_pairs
from paper import fee

def feature(row,o,h):
    if h not in (480,240) or o['h']*60!=h or o['at']!=row['observed']+480-h:
        raise ValueError('Wrong horizon')
    if o['future'] is None:return None
    p=o['p'];spread=o['ask']+o['no']-1;z=math.log(p/(1-p))
    opts=[]
    for side,ask in (('yes',o['ask']),('no',o['no'])):
        price=round(ask+.01,4);cost=price+fee(10,price)/10
        if not 0<price<1 or not 0<cost<1:continue
        sign=1 if side=='yes' else -1
        x=[z*sign,o['x'][2]*sign,spread,z*spread*sign,cost]
        if h==240:
            a=row['x']
            if len(a)!=8 or not all(math.isfinite(v) for v in a) or not 0<=a[0]<=1 or a[2]<0 or a[7]<0 or not row['observed']<o['at']-60:raise ValueError('Invalid lagged BTC features')
            sd=max(a[2],1e-9);b=max(.001,min(.999,a[0]))
            x+=[sign*math.log(b/(1-b))]
            x += [sign*max(-8.,min(8.,a[i]/(sd*math.sqrt(n)))) for i,n in ((1,8),(3,3),(4,5),(5,15))]
            x += [min(5.,a[7]/sd)]
        opts.append(dict(side=side,price=price,cost=cost,x=x,supported=o['future']['worst_'+side]<=price+1e-9,won=int((side=='yes')==bool(row['outcome']))))
    return dict(close=row['observed']+480,receipt=row['settled'],at=o['at'],options=opts) if opts else None

def run(rows_path,quotes_path):
    rows=checked(rows_path,ROWS_SHA)
    quotes=checked(quotes_path,QUOTES_SHA)
    if len(rows)!=6499 or len(quotes)!=6499 or len({r['ticker'] for r in rows})!=6499 or set(quotes)!={r['ticker'] for r in rows}:raise ValueError('Unexpected matched archive')
    parts=defaultdict(list);coverage=defaultdict(lambda:dict(markets=0,matched=0))
    for r in sorted(rows,key=lambda r:r['observed']):
        close=r['observed']+480;settled=r['settled'];p='train' if close<CAL else 'validation' if close<TEST else 'test'
        if not close<CEILING or not close<=settled<CEILING:raise ValueError('Protected/invalid market')
        if (p=='train' and settled>=CAL-900) or (p=='validation' and settled>=TEST-900):continue
        coverage[p]['markets']+=1
        a=market_windows(r,quotes[r['ticker']]);obs={o['h']:o for o in a['obs']}
        if not all(h in obs for h in (8,4)):continue
        pair=[feature(r,obs[h//60],h) for h in (480,240)]
        if any(x is None for x in pair):continue
        parts[p].append(pair);coverage[p]['matched']+=1
    for p in ('train','validation','test'):coverage[p]['days']=len({int(x[0]['close']//86400) for x in parts[p]})
    out=dict(scope='Reused historical lagged minute quote worst-support proxy; not contemporaneous acquisition or actual fills, no independent holdout or orders.',coverage=dict(coverage),results={},quality={},diagnostic={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    if any(coverage[p]['matched']<n or coverage[p]['days']<7 for p,n in (('train',500),('validation',400),('test',400))):return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    base8=fit([p[0] for p in parts['train']],5);base4=fit([p[1] for p in parts['train']],5);aug4=fit([p[1] for p in parts['train']],11)
    for p in ('validation','test'):
        a=probabilities([x[0] for x in parts[p]],base8);b=probabilities([x[1] for x in parts[p]],base4);c=probabilities([x[1] for x in parts[p]],aug4)
        ab=list(zip(a,b));ac=list(zip(a,c))
        out['results'][p]=dict(quote480=replay_pairs(ab,(0,)),quote240=replay_pairs(ab,(1,)),aug240=replay_pairs(ac,(1,)),first_quote=replay_pairs(ab,(0,1)),first_aug=replay_pairs(ac,(0,1)))
        out['quality'][p]={k:quality(v) for k,v in (('quote480',a),('quote240',b),('aug240',c))}
        out['diagnostic'][p]={k:diagnostic(v) for k,v in (('quote480',a),('quote240',b),('aug240',c))}
        out['paired'][p]=paired(b,c)
        print(p,coverage[p],{k:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected','intents_by_horizon')} for k,v in out['results'][p].items()},out['paired'][p],flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('rows','quotes','output'):p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.rows,a.quotes)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
