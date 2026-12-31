"""M100: fixed direct budget-scaled payoff research."""
import argparse,math,json
from pathlib import Path
from collections import defaultdict
from statistics import mean
from king_debit_cap import resized,replay
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_paired_calendar import ALT_FIT,ALT_CAL,ALT_BLOCKS
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_paired_calibration import positive_supported,correction,adjusted
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities
from king_adverse_value import joint_ev
from structural import paired_ci
CAP=.10

def features(o):
    if len(o['x'])!=8 or not 0<o['qty']<=10:raise ValueError('Invalid prior quantity')
    return o['x']+[math.log(o['qty'])]
def payoff(o):
    return (o['qty']*o['won']-o['debit'])/CAP if o['supported'] else 0.
def fit_direct(rows):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import Ridge
    x=[];y=[];w=[]
    for r in rows:
        for o in r['options']:
            x.append(features(o));y.append(payoff(o));w.append(1/len(r['options']))
    m=make_pipeline(StandardScaler(),Ridge(alpha=50))
    return m.fit(x,y,ridge__sample_weight=w)
def clip_total(total,o):
    if not math.isfinite(total) or not all(math.isfinite(o[k]) for k in ('qty','debit')) or not 0<o['debit']<=CAP or not 0<o['qty']<=10:
        raise ValueError('Invalid budget payoff')
    return max(-o['debit'],min(o['qty']-o['debit'],total))

def direct_score(rows,m):
    out=[]
    for r in rows:
        opts=[]
        for o in r['options']:
            total=float(m.predict([features(o)])[0])*CAP
            total=clip_total(total,o)
            opts.append(dict(o,direct=total/o['qty']))
        out.append(dict(r,options=opts))
    return out
def choose(row,balance):
    if not math.isfinite(balance) or balance<=0:return None
    a=[]
    for o in row['options']:
        c,p,e=o['cost'],o['p'],o['direct'];cond=p-c
        if not all(math.isfinite(v) for v in (c,p,e,o['debit'])) or not 0<c<1 or not 0<=p<=1 or not 0<o['debit']<=CAP:raise ValueError('Invalid predicted payoff or cost')
        if e<.05 or cond<.05:continue
        if o['debit']>min(balance,balance*min(.02,.25*cond/(1-c))):continue
        a.append(o)
    return max(a,key=lambda o:(o['direct'],o['side']),default=None)
def replay_direct(rows):
    balance=peak=2000.;available=-math.inf;intents=supports=wins=0;spent=qty=dd=expected=0.;daily=defaultdict(float)
    for r in rows:
        daily[int(r['close']//86400)]+=0.
        if r['at']<=available:continue
        a=choose(r,balance)
        if a is None:continue
        intents+=1;expected+=a['qty']*a['direct']
        if a['supported']:
            supports+=1;wins+=a['won'];spent+=a['debit'];qty+=a['qty'];net=a['qty']*a['won']-a['debit'];balance+=net;daily[int(r['close']//86400)]+=net;peak=max(peak,balance);dd=max(dd,peak-balance);available=r['receipt']
    return dict(markets=len(rows),intents=intents,supported=supports,wins=wins,pnl=round(balance-2000,5),spent=round(spent,5),expected=round(expected,5),drawdown=round(dd,5),supported_quantity=round(qty,5),positive_days=sum(x>0 for x in daily.values()),daily_net=dict(daily))
def errors(rows):
    diffs=[];meta=[];base=[];alt=[]
    for r in rows:
        if not r['options']:continue
        a=[];b=[]
        for o in r['options']:
            y=payoff(o);pred=joint_ev(o['s'],o['s']*o['p'],o['cost'])*o['qty']/CAP;d=o['direct']*o['qty']/CAP
            a.append((pred-y)**2);b.append((d-y)**2)
        base.append(mean(a));alt.append(mean(b));diffs.append(mean(b)-mean(a));meta.append(dict(observed=r['close']))
    return dict(factorized_mse=mean(base),direct_mse=mean(alt),paired_delta=paired_ci(meta,diffs))
def run(root):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Fixed budget payoff regression on reused historical four-minute print-support proxy, no actual fills/orders or independent holdout.',calendars={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for name,fit_cut,cal_cut,blocks in (('original','2026-07-08','2026-07-12',(('2026-07-12','2026-07-16'),('2026-07-16','2026-07-21'))),('alternate',ALT_FIT,ALT_CAL,ALT_BLOCKS)):
        a,b=ts(fit_cut),ts(cal_cut);tr0=[x for x in orig if eligible(x,a)];ca0=[x for x in orig if a<=x[0]['close']<b and eligible(x,b)]
        tr=[resized(x[1],ev[x[1]['close']],'centicent') for x in tr0];tr=[r for r in tr if r['options']];ca=[resized(x[1],ev[x[1]['close']],'centicent') for x in ca0]
        m=fit_fixed(tr);dr=fit_direct(tr);shift=correction(positive_supported(probabilities(ca,m)))
        v=dict(fit=len(tr),calibration=len(ca),intercept=shift,blocks={});out['calendars'][name]=v
        for lo,hi in blocks:
            target=[resized(x[1],ev[x[1]['close']],'centicent') for x in orig if ts(lo)<=x[0]['close']<ts(hi)]
            r=probabilities(target,m);x=direct_score(r,dr);v['blocks'][lo]=dict(results=dict(base=replay(r),direct=replay_direct(x)),budget_payoff_error=errors(x))
            if shift is not None:v['blocks'][lo]['results']['base_corrected']=replay(adjusted(r,shift))
            print(name,lo,{k:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected')} for k,v in v['blocks'][lo]['results'].items()},v['blocks'][lo]['budget_payoff_error'],flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external report path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
