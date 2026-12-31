"""M90: fixed all-inclusive debit cap historical economic research."""
import argparse,math,json
from pathlib import Path
from collections import defaultdict
from decimal import Decimal as D
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_paired_calendar import ALT_FIT,ALT_CAL,ALT_BLOCKS
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_paired_calibration import positive_supported,correction,adjusted
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities,quality,diagnostic
from king_common_dynamics import paired
from king_size_aware import debit
from king_corrected_size import screen
CAP=D('.10')
STEP=D('.01')
FEE=('cent','centicent')

def size_for_price(price,kind):
    lo,hi=0,1000
    while lo<hi:
        mid=(lo+hi+1)//2
        if debit(price,kind,STEP*mid)<=CAP:lo=mid
        else:hi=mid-1
    return STEP*lo

def resized(row,ev,kind):
    opts=[]
    for o in row['options']:
        q=size_for_price(o['price'],kind)
        if not q:continue
        d=debit(o['price'],kind,q);c=float(d/q)
        if not 0<c<1:continue
        x=list(o['x']);x[5]=c
        opts.append(dict(o,x=x,cost=c,qty=float(q),debit=float(d),supported=screen(ev,o['side'],o['price'],q)))
    return dict(row,options=opts)

def choose(options,balance):
    if not math.isfinite(balance) or balance<=0:return None
    a=[]
    for o in options:
        p,s,c=o['p'],o['s'],o['cost'];e=s*(p-c);cond=p-c
        if not all(math.isfinite(x) for x in (p,s,c,o['qty'],o['debit'])) or not 0<=p<=1 or not 0<=s<=1 or not 0<c<1 or not 0<o['qty']<=10 or not 0<o['debit']<=float(CAP):raise ValueError('Invalid joint probabilities or budget')
        if e<.05 or cond<.05:continue
        if o['debit']>min(balance,balance*min(.02,.25*cond/(1-c))):continue
        a.append(dict(o,edge=e))
    return max(a,key=lambda o:(o['edge'],o['side']),default=None)

def replay(rows):
    balance=peak=2000.;available=-math.inf;intents=supports=wins=0;spent=dd=expected=qty=maxdebit=0.;daily=defaultdict(float)
    for r in rows:
        daily[int(r['close']//86400)]+=0.
        if r['at']<=available:continue
        a=choose(r['options'],balance)
        if a is None:continue
        intents+=1;expected+=a['qty']*a['edge'];maxdebit=max(maxdebit,a['debit'])
        if a['supported']:
            supports+=1;wins+=a['won'];spent+=a['debit'];qty+=a['qty'];net=a['qty']*a['won']-a['debit'];balance+=net;daily[int(r['close']//86400)]+=net
            peak=max(peak,balance);dd=max(dd,peak-balance);available=r['receipt']
    return dict(markets=len(rows),intents=intents,supported=supports,wins=wins,pnl=round(balance-2000,5),spent=round(spent,5),expected=round(expected,5),drawdown=round(dd,5),supported_quantity=round(qty,5),max_proposed_debit=maxdebit,positive_days=sum(x>0 for x in daily.values()),daily_net=dict(daily))

def run(root):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Fixed all-inclusive $.10 debit cap on historical support proxy, modeled fee routes, no actual fill or independent holdout.',cap=str(CAP),calendars={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for name,fit_cut,cal_cut,blocks in (('original','2026-07-08','2026-07-12',(('2026-07-12','2026-07-16'),('2026-07-16','2026-07-21'))),('alternate',ALT_FIT,ALT_CAL,ALT_BLOCKS)):
        a,b=ts(fit_cut),ts(cal_cut);train=[x for x in orig if eligible(x,a)];cal=[x for x in orig if a<=x[0]['close']<b and eligible(x,b)]
        if len(train)<500 or days(train)<7 or len(cal)<200 or days(cal)<4:raise ValueError('Insufficient earlier calendar')
        out['calendars'][name]={}
        for kind in FEE:
            tr=[resized(x[1],ev[x[1]['close']],kind) for x in train];tr=[x for x in tr if x['options']]
            ca=[resized(x[1],ev[x[1]['close']],kind) for x in cal]
            m=fit_fixed(tr);pos=positive_supported(probabilities(ca,m));shift=correction(pos)
            v=dict(fit=len(tr),calibration=len(ca),cal_positive_supported=len(pos),intercept=shift,blocks={})
            out['calendars'][name][kind]=v
            if shift is None:v['qualification']='INSUFFICIENT_CALIBRATION_SUPPORT'
            for lo,hi in blocks:
                target=[resized(x[1],ev[x[1]['close']],kind) for x in orig if ts(lo)<=x[0]['close']<ts(hi)]
                r=probabilities(target,m);entry=dict(results=dict(baseline=replay(r)),quality=dict(baseline=quality(r)),diagnostic=dict(baseline=diagnostic(r)))
                if shift is not None:
                    c=adjusted(r,shift);entry['results']['corrected']=replay(c);entry['quality']['corrected']=quality(c);entry['diagnostic']['corrected']=diagnostic(c);entry['paired']=paired(r,c)
                v['blocks'][lo]=entry
                print(name,kind,lo,'shift',shift,{k:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected','supported_quantity','max_proposed_debit')} for k,v in entry['results'].items()},flush=True)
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
