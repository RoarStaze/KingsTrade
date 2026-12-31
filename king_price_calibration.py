"""M92: predeclared two-group conditional calibration research."""
import argparse,json,math
from pathlib import Path
from scipy.special import expit
from king_debit_cap import resized,replay
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_paired_calendar import ALT_FIT,ALT_CAL,ALT_BLOCKS
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_paired_calibration import correction,adjusted
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities,quality,diagnostic
from king_adverse_value import joint_ev
from king_common_dynamics import paired

def segment(price):
    if not 0<price<1:raise ValueError('Invalid price')
    return 'cheap' if price<.3 else 'other'
def calibration_points(rows):
    out=[]
    for r in rows:
        opts=[(joint_ev(o['s'],o['s']*o['p'],o['cost']),o['side'],o) for o in r['options']]
        if not opts:continue
        e,_,a=max(opts,key=lambda x:x[:2])
        if e>0 and a['supported']:out.append(dict(close=r['close'],p=a['p'],won=a['won'],price=a['price']))
    return out
def fit_segments(points):
    g=correction(points)
    if g is None:return None
    a={'global':g,'groups':{}}
    for k in ('cheap','other'):
        p=[r for r in points if segment(r['price'])==k];b=correction(p);n=len(p);w=n/(n+100)
        a['groups'][k]=dict(n=n,local=b,shift=g if b is None else (1-w)*g+w*b)
    return a
def apply(rows,fit):
    out=[]
    for r in rows:
        opts=[]
        for o in r['options']:
            p=o['p'];b=fit['groups'][segment(o['price'])]['shift']
            if b:
                q=max(.001,min(.999,p));p=min(p,float(expit(math.log(q/(1-q))+b)))
            opts.append(dict(o,p=p))
        out.append(dict(r,options=opts))
    return out

def run(root):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Earlier-only price-segment correction on reused ten-cent direct fee proxy, no independent holdout, actual fills or orders.',calendars={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for name,fit_cut,cal_cut,blocks in (('original','2026-07-08','2026-07-12',(('2026-07-12','2026-07-16'),('2026-07-16','2026-07-21'))),('alternate',ALT_FIT,ALT_CAL,ALT_BLOCKS)):
        a,b=ts(fit_cut),ts(cal_cut);train=[x for x in orig if eligible(x,a)];cal=[x for x in orig if a<=x[0]['close']<b and eligible(x,b)]
        if len(train)<500 or days(train)<7 or len(cal)<200 or days(cal)<4:raise ValueError('Insufficient earlier calendar')
        tr=[resized(x[1],ev[x[1]['close']],'centicent') for x in train];tr=[x for x in tr if x['options']]
        ca=[resized(x[1],ev[x[1]['close']],'centicent') for x in cal]
        m=fit_fixed(tr);pos=calibration_points(probabilities(ca,m));f=fit_segments(pos)
        v=dict(fit=len(tr),calibration=len(ca),cal_positive_supported=len(pos),offsets=f,blocks={})
        out['calendars'][name]=v
        if f is None:v['qualification']='INSUFFICIENT_CALIBRATION_SUPPORT';continue
        for lo,hi in blocks:
            target=[resized(x[1],ev[x[1]['close']],'centicent') for x in orig if ts(lo)<=x[0]['close']<ts(hi)]
            r=probabilities(target,m);c=adjusted(r,f['global']);g=apply(r,f)
            v['blocks'][lo]=dict(results={k:replay(z) for k,z in (('baseline',r),('global',c),('segment',g))},quality={k:quality(z) for k,z in (('baseline',r),('global',c),('segment',g))},diagnostic={k:diagnostic(z) for k,z in (('baseline',r),('global',c),('segment',g))},paired=paired(c,g))
            print(name,lo,f,{k:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected')} for k,v in v['blocks'][lo]['results'].items()},flush=True)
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
