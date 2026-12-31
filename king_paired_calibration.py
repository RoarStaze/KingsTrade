"""M83: frozen earlier-only four-minute conditional calibration research."""
import argparse,math,json
from pathlib import Path
from scipy.special import expit
from scipy.optimize import minimize_scalar
from king_paired_joint import parse,replay_pairs
from king_paired_walkforward import eligible,days,ts
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities,quality,diagnostic
from king_adverse_value import joint_ev
from king_common_dynamics import paired

def positive_supported(rows):
    out=[]
    for r in rows:
        opts=[(joint_ev(o['s'],o['s']*o['p'],o['cost']),o['side'],o) for o in r['options']]
        if not opts:continue
        e,_,a=max(opts,key=lambda v:v[:2])
        if e>0 and a['supported']:out.append(dict(close=r['close'],p=a['p'],won=a['won']))
    return out

def correction(rows):
    if len(rows)<100 or len({int(r['close']//86400) for r in rows})<4 or min(sum(x['won'] for x in rows),len(rows)-sum(x['won'] for x in rows))<10:return None
    z=[math.log(max(.001,min(.999,r['p']))/(1-max(.001,min(.999,r['p'])))) for r in rows]
    import numpy as np
    z=np.asarray(z);y=np.asarray([r['won'] for r in rows])
    def loss(b):
        x=z+b
        return float(np.sum(np.logaddexp(0,x)-y*x)+30*b*b)
    a=minimize_scalar(loss,bounds=(-3.,0.),method='bounded',options={'xatol':1e-10})
    if not a.success:raise ValueError('Conditional correction fit failed')
    return min(0.,float(a.x)) if loss(a.x)<loss(0.) else 0.

def adjusted(rows,b):
    if not math.isfinite(b) or b>0:raise ValueError('Correction may not increase probability')
    out=[]
    for r in rows:
        ops=[]
        for o in r['options']:
            if b==0.:p=o['p']
            else:
                p=max(.001,min(.999,o['p']));p=min(o['p'],float(expit(math.log(p/(1-p))+b)))
            ops.append(dict(o,p=p))
        out.append(dict(r,options=ops))
    return out

def run_calendar(root,fit_cut,cal_cut,blocks,scope):
    if not ts(fit_cut)<ts(cal_cut) or not blocks or blocks[0][0]!=cal_cut or any(ts(lo)>=ts(hi) for lo,hi in blocks) or any(x[1]!=y[0] for x,y in zip(blocks,blocks[1:])):
        raise ValueError('Invalid fixed calibration calendar')
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    items=[parse(v) for day in d['days'].values() for v in day['data']]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    p=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    a,b=ts(fit_cut),ts(cal_cut)
    train=[x for x in p if eligible(x,a)];cal=[x for x in p if a<=x[0]['close']<b and eligible(x,b)]
    if len(train)<500 or days(train)<7 or len(cal)<200 or days(cal)<4:raise ValueError('Insufficient chronological population')
    m=fit_fixed([x[1] for x in train]);calp=probabilities([x[1] for x in cal],m)
    positive=positive_supported(calp);shift=correction(positive)
    out=dict(scope=scope,training=len(train),calibration=len(cal),cal_positive_supported=len(positive),cal_days=len({int(x['close']//86400) for x in positive}),cal_win_rate=sum(x['won'] for x in positive)/len(positive) if positive else None,cal_mean_pred=sum(x['p'] for x in positive)/len(positive) if positive else None,intercept=shift,blocks={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    if shift is None:return dict(out,qualification='INSUFFICIENT_CALIBRATION_SUPPORT')
    for lo,hi in blocks:
        pairs=[x for x in p if ts(lo)<=x[0]['close']<ts(hi)];r=probabilities([x[1] for x in pairs],m);c=adjusted(r,shift)
        base=list(zip([x[0] for x in pairs],r));adj=list(zip([x[0] for x in pairs],c))
        out['blocks'][lo]=dict(results=dict(baseline=replay_pairs(base,(1,)),corrected=replay_pairs(adj,(1,))),quality=dict(baseline=quality(r),corrected=quality(c)),diagnostic=dict(baseline=diagnostic(r),corrected=diagnostic(c)),paired=paired(r,c))
        print(lo,shift,{k:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected')} for k,v in out['blocks'][lo]['results'].items()},flush=True)
    return out
def run(root):
    return run_calendar(root,'2026-07-08','2026-07-12',
                        (('2026-07-12','2026-07-16'),('2026-07-16','2026-07-21')),
                        'Fixed earlier conditional correction on reused July four-minute support proxies; no actual fills, independent holdout or orders.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
