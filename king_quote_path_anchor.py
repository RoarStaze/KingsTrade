"""M165: quote-only two-checkpoint path ablation with same economic support heads."""
import argparse,json,math
from pathlib import Path
from king_checkpoint_trajectory import features,deltas
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_debit_cap import FEE,resized,replay
from king_reverse_factorization import market_inputs,market_example,fit_reverse,decode,summarize
from king_joint_depth import predict_binary
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_source_direction import scores
from king_coinflip_diagnostic import band,BANDS,paired_bootstrap
from king_common_dynamics import paired
PRIOR_SHA='d0f2f5cb730dd1f29fb21766843880720742c01eddfc2375df9dd599e6e7643d'
NAMES=('raw','anchor','quote_path')

def quote_path(early,late):
    d=deltas(early,late)
    x=market_inputs(late,8)
    if d is None:return None
    return [x[0],d[0]]

def predictions(rows,common,path,w,l):
    pred={k:[] for k in NAMES};forecasts=[]
    for early,late in rows:
        x,y=market_example(late,8);z=quote_path(early,late)
        opts={k:[] for k in NAMES}
        if x is not None:
            if z is None:raise ValueError('Missing earlier quote')
            ps=dict(raw=anchor_predict(x,None),anchor=anchor_predict(x,common),quote_path=anchor_predict(z,path))
            forecasts.append(dict(close=late['close'],yes=y,early=anchor_predict(market_inputs(early,8),None),**ps))
            st=[(o,predict_binary(w,o['x'][:8]),predict_binary(l,o['x'][:8])) for o in late['options']]
            for k,p in ps.items():
                for o,sw,sl in st:
                    u=p if o['side']=='yes' else 1-p;s,q=decode(u,sw,sl)
                    opts[k].append(dict(o,s=s,p=q))
        for k in NAMES:pred[k].append(dict(late,options=opts[k]))
    return pred,forecasts

def forecast_summary(r):
    y=[v['yes'] for v in r];day=[v['close']//86400 for v in r];p=[v['raw'] for v in r]
    return dict(count=len(r),scores={k:scores(y,[v[k] for v in r]) for k in (*NAMES,'early')},
                paired={k:paired_bootstrap(y,[v[k] for v in r],p,day) for k in ('anchor','quote_path','early')})

def run(root,prior):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected archive policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Reused historical quote-path ablation only; no actual fills, protected labels, or promotion.',prior_sha=PRIOR_SHA,source_sha=SOURCE_SHA,results={},authorizes_orders=False,authorizes_promotion=False,no_trade=dict(trades=0,pnl=0.))
    for fee in FEE:
        pred={k:[] for k in NAMES};forecasts=[];ref=prior['results'][fee]
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo);tr=[p for p in orig if eligible(p,t)];ta=[p for p in orig if t<=p[0]['close']<t+86400]
            def row(p):return p[0],resized(p[1],ev[p[1]['close']],fee)
            tr=[row(p) for p in tr];ta=[row(p) for p in ta];bt=[b for _,b in tr if b['options']]
            rr=ref['coverage'][lo]
            if len(bt)!=rr['train'] or len(ta)!=rr['target']:raise ValueError('M161 earlier coverage mismatch')
            if not rr['qualified']:continue
            fx=[(market_example(b,8),quote_path(a,b)) for a,b in tr if b['options']]
            x=[v[0][0] for v in fx];z=[v[1] for v in fx];y=[v[0][1] for v in fx]
            m=fit_reverse(bt,8);c=fit_anchor(x,y);q=fit_anchor(z,y)
            if m is None or c is None or q is None:raise ValueError('M161 qualified training mismatch')
            _,_,w,l=m;p,fr=predictions(ta,c,q,w,l)
            for k in NAMES:pred[k].extend(p[k])
            forecasts.extend(fr)
        report=forecast_summary(forecasts)
        for k in ('raw','anchor'):
            if json.loads(json.dumps(replay(pred[k])))!=ref['results'][k]['replay'] or report['scores'][k]!=ref['accuracy'][k]:raise ValueError('M161 comparator mismatch')
        out['results'][fee]=dict(forecast=report,bands={k:forecast_summary([r for r in forecasts if band(r['raw'])==k]) for k in BANDS},
                                economics={k:summarize(v) for k,v in pred.items()},paired_value=paired(pred['raw'],pred['quote_path']))
        print(fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in out['results'][fee]['economics'].items()},report['scores'],flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
