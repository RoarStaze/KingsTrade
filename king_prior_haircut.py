"""M97: fixed earlier-only conditional overconfidence uncertainty diagnostic."""
import argparse,json,math
from pathlib import Path
from king_debit_cap import resized,replay
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_paired_calibration import positive_supported,correction,adjusted
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities,quality,diagnostic
from king_common_dynamics import paired
from structural import paired_ci

def fit_haircut(points):
    if len(points)<100 or len({int(r['close']//86400) for r in points})<5 or min(sum(x['won'] for x in points),len(points)-sum(x['won'] for x in points))<10:return None
    stats=paired_ci([dict(observed=x['close']) for x in points],[x['p']-x['won'] for x in points])
    return dict(stats,haircut=max(0.,min(1.,stats['high'])))
def apply(rows,h):
    if not math.isfinite(h) or not 0<=h<=1:raise ValueError('Invalid nonnegative haircut')
    return [dict(r,options=[dict(o,p=max(0.,o['p']-h)) for o in r['options']]) for r in rows]

def run(root):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)};orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    a,b=ts('2026-07-08'),ts('2026-07-13');train=[x for x in orig if eligible(x,a)];cal=[x for x in orig if a<=x[0]['close']<b and eligible(x,b)]
    if len(train)<500 or days(train)<7 or len(cal)<200 or days(cal)<5:raise ValueError('Insufficient prior calendar')
    tr=[resized(x[1],ev[x[1]['close']],'centicent') for x in train];tr=[x for x in tr if x['options']]
    ca=[resized(x[1],ev[x[1]['close']],'centicent') for x in cal]
    m=fit_fixed(tr);pos=positive_supported(probabilities(ca,m));h=fit_haircut(pos);g=correction(pos)
    out=dict(scope='Prior-only day-block conditional haircut on reused four-minute print support proxy; no independent holdout, actual fills or orders.',training=len(tr),calibration=len(ca),positive_supported=len(pos),global_logit=g,haircut=h,blocks={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    if h is None or g is None:return dict(out,qualification='INSUFFICIENT_PRIOR_CALIBRATION')
    for lo,hi in (('2026-07-13','2026-07-17'),('2026-07-17','2026-07-21')):
        target=[resized(x[1],ev[x[1]['close']],'centicent') for x in orig if ts(lo)<=x[0]['close']<ts(hi)]
        r=probabilities(target,m);c=adjusted(r,g);k=apply(r,h['haircut'])
        out['blocks'][lo]=dict(results={n:replay(z) for n,z in (('baseline',r),('global',c),('haircut',k))},quality={n:quality(z) for n,z in (('baseline',r),('global',c),('haircut',k))},diagnostic={n:diagnostic(z) for n,z in (('baseline',r),('global',c),('haircut',k))},paired=paired(c,k))
        print(lo,h,{n:{a:v[a] for a in ('intents','supported','wins','pnl','spent','drawdown','expected')} for n,v in out['blocks'][lo]['results'].items()},flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external report path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
