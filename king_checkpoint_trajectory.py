"""M161: causal two-checkpoint trajectory features for a later snapshot."""
import argparse,json,math
from pathlib import Path
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_debit_cap import resized,FEE,replay
from king_pooled_joint import fit_fixed
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,predict_binary
from king_reverse_factorization import market_inputs,market_example,fit_reverse,decode,summarize
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_source_direction import scores
PRIOR_SHA='2d2b2664f86040afcf8922c6aace246f94c1cedb8ca63d3c9c33168b9f3f9abb'
NAMES=('base','trajectory','raw','anchor','trajectory_anchor')

def deltas(early,late):
    if (early['close']!=late['close'] or early['receipt']!=late['receipt'] or early['close']-early['at']!=480
        or late['close']-late['at']!=240 or early['at']>=late['at']):raise ValueError('Invalid prior checkpoint clock')
    x=market_inputs(early,8);z=market_inputs(late,8)
    if x is None or z is None:return None
    return [z[0]-x[0],z[4]-x[4]]

def expand(early,late):
    d=deltas(early,late)
    if d is None:return dict(late,options=[])
    return dict(late,options=[dict(o,x=o['x']+[v*(1 if o['side']=='yes' else -1) for v in d]) for o in late['options']])

def features(early,late):
    x,y=market_example(late,8);d=deltas(early,late)
    if x is None or d is None:return None,None,None
    return x,[*x,*d],y

def model_predictions(rows,base,common,traj,w,l):
    pred={k:[] for k in ('raw','anchor','trajectory_anchor')};acc={k:[] for k in pred}
    for (early,late),b in zip(rows,base):
        if late['close']!=b['close']:raise ValueError('Mismatched row')
        x,z,y=features(early,late)
        for k,m,v in (('raw',None,x),('anchor',common,x),('trajectory_anchor',traj,z)):
            opts=[]
            if v is not None:
                p=anchor_predict(v,m);acc[k].append((y,p))
                for o in b['options']:
                    u=p if o['side']=='yes' else 1-p
                    s,q=decode(u,predict_binary(w,o['x'][:8]),predict_binary(l,o['x'][:8]))
                    opts.append(dict(o,s=s,p=q))
            pred[k].append(dict(b,options=opts))
    return pred,acc

def run(root,prior):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Reused historical strictly prior snapshot trajectory diagnostic; no actual fills or promotion.',prior_sha=PRIOR_SHA,source_sha=SOURCE_SHA,results={},authorizes_orders=False,authorizes_promotion=False,no_trade=dict(trades=0,pnl=0.))
    for fee in FEE:
        allbase=[];pred={k:[] for k in NAMES};acc={k:[] for k in ('raw','anchor','trajectory_anchor')};cov={}
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo)
            tr=[p for p in orig if eligible(p,t)];ta=[p for p in orig if t<=p[0]['close']<t+86400]
            if dict(training=len(tr),matched=len(ta))!=prior['daily_coverage'][lo]:raise ValueError('M108 coverage mismatch')
            def row(p):return p[0],resized(p[1],ev[p[1]['close']],fee)
            tr=[row(p) for p in tr];ta=[row(p) for p in ta]
            bt=[b for _,b in tr if b['options']];ba=[b for _,b in ta]
            base=probabilities(ba,fit_fixed(bt));allbase.extend(base)
            xt=[r for a,b in tr if (r:=expand(a,b))['options']];xa=[expand(a,b) for a,b in ta]
            if len(xt)!=len(bt) or any(len(x['options'])!=len(y['options']) for x,y in zip(xa,ba)):raise ValueError('Unmatched trajectory availability')
            m=fit_reverse(bt,8);fx=[features(a,b) for a,b in tr if b['options']]
            x,z,y=zip(*fx);c=fit_anchor(x,y);q=fit_anchor(z,y)
            ok=m is not None and c is not None and q is not None
            cov[lo]=dict(train=len(bt),target=len(ba),qualified=ok)
            if not ok:continue
            pred['base'].extend(base);pred['trajectory'].extend(probabilities(xa,fit(xt,10)))
            _,_,w,l=m
            pp,aa=model_predictions(ta,ba,c,q,w,l)
            for k in pp:pred[k].extend(pp[k]);acc[k].extend(aa[k])
        base=replay(allbase);ref=prior['results'][fee]['240']
        if any(json.loads(json.dumps(v))!=ref[k] for k,v in base.items()):raise ValueError('M108 late replay mismatch')
        if len(pred['base'])<500 or sum(v['qualified'] for v in cov.values())<7:
            out['results'][fee]=dict(qualification='INSUFFICIENT_EARLIER_MATCHED_STATES',coverage=cov);continue
        report=dict(coverage=cov,results={k:summarize(v) for k,v in pred.items()},
                    accuracy={k:scores([r[0] for r in a],[r[1] for r in a]) for k,a in acc.items()},
                    paired=dict(trajectory=paired(pred['base'],pred['trajectory']),trajectory_anchor=paired(pred['anchor'],pred['trajectory_anchor'])))
        out['results'][fee]=report
        print(fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in report['results'].items()},report['accuracy'],flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
