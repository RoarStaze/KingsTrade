"""M211: frozen selection cost-envelope stress, never an executable quote claim."""
import argparse,json,math
from collections import defaultdict
from decimal import Decimal as D
from pathlib import Path

from king_checkpoint_replay import SOURCE_SHA,HORIZONS
from king_quote_calibration import checked
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized,replay,choose,size_for_price
from king_size_aware import debit
from king_daily_checkpoints import replay_daily
from king_economic_weight import fit_conditional

M108_SHA='2d2b2664f86040afcf8922c6aace246f94c1cedb8ca63d3c9c33168b9f3f9abb'
M189_SHA='ae5539925055944939a8a70c02a70277344482dac4ac520de224fab4a472f2a9'
M192_SHA='c2afe97eb96df16640d71fc0abd59b959d819bf9a5f700102ad6de2eb950fdcb'
CAP=D('.10')

def price_stress(side,original,bid,ask):
    p,b,a=map(lambda v:D(str(v)),(original,bid,ask))
    if side not in ('yes','no') or not all(v.is_finite() for v in (p,b,a)) or not 0<b<=a<1 or not 0<p<1:
        raise ValueError('Invalid original price/envelope')
    return max(p,a if side=='yes' else 1-b)

def frozen_tape(pairs,indices):
    balance=2000.;available=-math.inf;out=[]
    for pair in pairs:
        for i in indices:
            r=pair[i]
            if r['at']<=available:continue
            o=choose(r['options'],balance)
            if o is None:continue
            out.append(dict(o,close=r['close'],horizon=HORIZONS[i]))
            if o['supported']:
                balance+=o['qty']*o['won']-o['debit'];available=r['receipt']
            break
    return out

def stats(events):
    q=spent=net=peak=dd=D(0);daily=defaultdict(lambda:D(0));caps=wins=0;maxdebit=D(0)
    for day,quantity,cost,won in events:
        v=quantity*won-cost;net+=v;q+=quantity;spent+=cost;daily[day]+=v
        peak=max(peak,net);dd=max(dd,peak-net);caps+=cost>CAP;wins+=won
        maxdebit=max(maxdebit,cost)
    return dict(supported=len(events),wins=wins,total_quantity=float(q),spent=float(spent),net=float(net),
                drawdown=float(dd),cap_exceeded=caps,max_debit=float(maxdebit),
                net_without_best_day=float(net-max([D(0),*daily.values()])))

def stress(events,envelopes,fee):
    original=[];fixed=[];capped=[];gaps=[];skipped=0
    for e in events:
        if not e['supported']:continue
        q=D(str(e['qty']));p=D(str(e['price']));d=debit(p,fee,q)
        if not 0<q<=10 or d!=D(str(e['debit'])) or e['won'] not in (0,1):
            raise ValueError('Frozen debit mismatch')
        b,a=envelopes[(e['close'],e['horizon'])]
        price=price_stress(e['side'],p,b,a);gaps.append(price-p)
        day=int(e['close']//86400);original.append((day,q,d,e['won']))
        cost=debit(price,fee,q)
        if cost<d:raise ValueError('Stress reduced original debit')
        fixed.append((day,q,cost,e['won']))
        newq=min(q,size_for_price(price,fee))
        newd=debit(price,fee,newq) if newq else D(0)
        if newq and newd<newq and newd<=CAP:
            capped.append((day,newq,newd,e['won']))
        else:skipped+=1
    return dict(original=stats(original),fixed=stats(fixed),capped=stats(capped),
                price_higher=sum(g>0 for g in gaps),
                mean_extra_price=float(sum(gaps,D(0))/len(gaps)) if gaps else None,
                max_extra_price=float(max(gaps,default=D(0))),capped_skips=skipped,
                original_intents=len(events))

def check_tape(result,reference):
    o=result['original']
    if (result['original_intents']!=reference['intents'] or o['supported']!=reference['supported']
        or o['wins']!=reference['wins'] or round(o['net'],5)!=reference['pnl']
        or round(o['spent'],5)!=reference['spent'] or round(o['total_quantity'],5)!=reference['supported_quantity']
        or round(o['drawdown'],5)!=reference['drawdown']):
        raise ValueError('Frozen tape totals mismatch')

def run(root,m108,m189,m192):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected source')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:
        raise ValueError('Unexpected paired universe')
    ev={x[2][0]['close']:[v['evidence'] for v in pair] for x,pair in zip(items,raw)}
    envelopes={(x[2][0]['close'],h):(v['row']['bid'],v['row']['ask'])
               for x,pair in zip(items,raw) for h,v in zip(HORIZONS,pair)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Fixed original historical intents and support labels; conservative normalized cost envelope is not executable book depth or actual fills. Reused July only; no new selection or support.',
             archive_sha=SOURCE_SHA,fees={},no_trade=dict(net=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        early=[];late={k:[] for k in ('factorized','quantity','quantity_squared')}
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo)
            train=[p for p in orig if eligible(p,t)];target=[p for p in orig if t<=p[0]['close']<t+86400]
            if len(train)<500 or days(train)<7 or dict(training=len(train),matched=len(target))!=m108['daily_coverage'][lo]:
                raise ValueError('M108 daily coverage mismatch')
            for i in (0,1):
                tr=[resized(p[i],ev[p[0]['close']][i],fee) for p in train];tr=[r for r in tr if r['options']]
                ta=[resized(p[i],ev[p[0]['close']][i],fee) for p in target]
                n,s,w=fit_fixed(tr);p=probabilities(ta,(n,s,w))
                if i==0:early.extend(p)
                else:
                    late['factorized'].extend(p)
                    if dict(train=len(tr),matched=len(ta))!=m189['fees'][fee]['coverage'][lo]:
                        raise ValueError('M189 daily coverage mismatch')
                    for k,power in (('quantity',1),('quantity_squared',2)):
                        model,_=fit_conditional(tr,power);late[k].extend(probabilities(ta,(n,s,model)))
        if len(early)!=1226 or any(len(v)!=len(early) for v in late.values()):raise ValueError('Unexpected evaluation count')
        pairs={k:list(zip(early,v)) for k,v in late.items()}
        ref108=m108['results'][fee];ref189=m189['fees'][fee]['results'];ref192=m192['fees'][fee]['mixed']
        variants={
            'm108_480':(pairs['factorized'],(0,),ref108['480']),
            'm108_first':(pairs['factorized'],(0,1),ref108['first']),
            'm189_quantity':(pairs['quantity'],(1,),ref192['quantity']['late_only']),
            'm192_quantity_first':(pairs['quantity'],(0,1),ref192['quantity']['first']),
            'm192_squared_first':(pairs['quantity_squared'],(0,1),ref192['quantity_squared']['first'])
        }
        if json.loads(json.dumps(replay(late['quantity'])))!=ref189['quantity']['replay']:
            raise ValueError('M189 exact replay mismatch')
        out['fees'][fee]={}
        for name,(p,idx,ref) in variants.items():
            if json.loads(json.dumps(replay_daily(p,idx)))!=ref:
                raise ValueError('Exact prior replay mismatch: '+name)
            r=stress(frozen_tape(p,idx),envelopes,fee);check_tape(r,ref)
            out['fees'][fee][name]=r
            print(fee,name,r['original']['net'],r['fixed']['net'],r['capped']['net'],r['price_higher'],flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','m108-report','m189-report','m192-report','output'):
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.m108_report,M108_SHA),checked(a.m189_report,M189_SHA),checked(a.m192_report,M192_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
