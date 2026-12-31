"""M173: explicitly assumed-full-fill historical quote stress, not execution evidence."""
import argparse,json,math
from pathlib import Path
from datetime import datetime
from decimal import Decimal
from scipy.special import expit
from king_octnov_usd_forecast import load,align,BLOCKS,SOURCE_SHA
from king_octnov_flow_anchor import attach_flow,features
from king_market_intercept import fit_intercept,NAMES
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_source_direction import scores
from king_quote_calibration import checked
from king_paired_walkforward import ts
from king_debit_cap import FEE,size_for_price,choose,CAP
from king_size_aware import debit
PRIOR_SHA='2b1747d8df69e92ebbe9ac2b4dd3f0ab5a23c1fba77dd0e604565c8c0ea2f954'

def quote_options(row,p,route,extra):
    if not math.isfinite(p) or not 0<=p<=1 or extra not in (0,1):raise ValueError('Invalid quote stress inputs')
    opts=[]
    for side,price,win,prob in (('yes',row['ask'],row['yes'],p),('no',Decimal(1)-row['bid'],1-row['yes'],1-p)):
        price+=Decimal(extra)/100
        if not 0<price<1:continue
        q=size_for_price(float(price),route)
        if not q:continue
        d=debit(float(price),route,q);c=float(d/q)
        if not 0<c<1:continue
        opts.append(dict(side=side,price=float(price),cost=c,p=prob,s=1.,qty=float(q),debit=float(d),won=win))
    return opts

def stress(rows,k,fee,extra):
    from collections import defaultdict
    balance=peak=2000.;available=-math.inf;entries=wins=0;spent=dd=qty=expected=0.;daily=defaultdict(float);largest=0.
    for r in rows:
        day=int(r['close']//86400);daily[day]+=0.
        if r['at']<=available:continue
        a=choose(quote_options(r,r[k],fee,extra),balance)
        if a is None:continue
        entries+=1;wins+=a['won'];spent+=a['debit'];qty+=a['qty'];expected+=a['qty']*a['edge']
        net=a['qty']*a['won']-a['debit'];balance+=net;daily[day]+=net;largest=max(largest,net)
        peak=max(peak,balance);dd=max(dd,peak-balance);available=r['receipt']
    pnl=balance-2000.
    return dict(markets=len(rows),assumed_acquisitions=entries,wins=wins,assumed_spend=round(spent,5),simulated_net=round(pnl,5),
                simulated_drawdown=round(dd,5),assumed_quantity=round(qty,5),estimated_net=round(expected,5),positive_days=sum(v>0 for v in daily.values()),largest_win=largest,net_without_largest=pnl-largest,
                worst_leave_day_out=min((pnl-v for v in daily.values()),default=0.))

def run(path,prior):
    raw=checked(path,SOURCE_SHA);quotes={datetime.fromisoformat(v['row']['close']).timestamp():(Decimal(v['row']['bid']),Decimal(v['row']['ask'])) for v in raw['data']}
    rows=attach_flow(load(path),path);mr=align(rows);allpred=[];out=dict(scope='Historical optimistic assumed-full-acquisition quote stress, NO size-specific execution evidence, not profit proof.',source_sha=SOURCE_SHA,prior_sha=PRIOR_SHA,blocks={},continuous={},authorizes_orders=False,authorizes_promotion=False,no_trade=dict(simulated_net=0.,assumed_acquisitions=0))
    for lo,hi in BLOCKS:
        if lo not in prior['blocks']:continue
        a,b=ts(lo),ts(hi);tr=[r for r in mr if r['close']<a and r['receipt']<a-1800];ta=[r for r in mr if a<=r['close']<b]
        y=[r['yes'] for r in tr];shift=fit_intercept([r['logit'] for r in tr],y)
        mod={k:fit_anchor([features(r,k) for r in tr],y) for k in ('usd_anchor','flow_anchor')}
        pred=[dict(r,bid=quotes[r['close']][0],ask=quotes[r['close']][1],intercept=float(expit(r['logit']+shift)),**{k:anchor_predict(features(r,k),m) for k,m in mod.items()}) for r in ta]
        ref=prior['blocks'][lo]
        for k in NAMES:
            if scores([r['yes'] for r in pred],[r[k] for r in pred])!=ref['scores'][k]:raise ValueError('M171 fixed forecast mismatch')
        allpred.extend(pred)
        out['blocks'][lo]={f'{fee}_{extra}c':{k:stress(pred,k,fee,extra) for k in NAMES} for fee in FEE for extra in (0,1)}
    for k in NAMES:
        if scores([r['yes'] for r in allpred],[r[k] for r in allpred])!=prior['overall']['scores'][k]:raise ValueError('M171 overall forecast mismatch')
    for fee in FEE:
        for extra in (0,1):
            q={k:stress(allpred,k,fee,extra) for k in NAMES};out['continuous'][f'{fee}_{extra}c']=q
            print(fee,extra,{k:(v['assumed_acquisitions'],v['wins'],v['simulated_net']) for k,v in q.items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
