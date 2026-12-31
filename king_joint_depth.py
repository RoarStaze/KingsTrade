"""M68: acquisition-conditioned economic modeling, offline fixed-size diagnostic."""
import argparse
from collections import defaultdict
from decimal import Decimal
import json
import math
from pathlib import Path
from statistics import mean
from king_depth_context import AUGUST_BLOCKS,load_books
from king_fresh_depth import SOURCE_SHA,REPLICATION_SHA,load_rows,fresh_book_feature
from king_quote_calibration import checked
from king_adverse_value import fit_binary,predict_binary,joint_ev
from paper import fee
from structural import paired_ci

QTY=10
MARGIN=.05

def side_features(base,book,gap,sigma,log_volume,age,side,last):
    if (side not in ('yes','no') or len(base)!=4 or len(book)!=4 or not 0<last<1
        or sigma<0 or not all(math.isfinite(v) for v in [*base,*book,gap,sigma,log_volume,age]) or not 0<=age<=5):
        raise ValueError('Invalid pretrade feature')
    price=round(last+.01,4)
    if not 0<price<1:return None
    cost=price+fee(QTY,price)/QTY
    if not 0<cost<1:return None
    sign=1 if side=='yes' else -1
    gap=max(-8.,min(8.,gap/(max(sigma,1e-6)*math.sqrt(480))))
    x=[v*sign for v in base]+[gap*sign,cost,log_volume,age]+[v*sign for v in book]
    return dict(side=side,price=price,cost=cost,x=x)

def supported(ev,side,price):
    if side not in ('yes','no') or not 0<price<1:raise ValueError('Invalid support request')
    return sum((Decimal(q) for p,q in ev['post'][side] if Decimal(p)<=Decimal(str(price))),Decimal(0))>=QTY

def choose_fixed(options,balance):
    if not math.isfinite(balance) or balance<=0:return None
    candidates=[]
    for o in options:
        p,s,c=o['p'],o['s'],o['cost']
        if not all(math.isfinite(v) for v in (p,s,c)) or not 0<=p<=1 or not 0<=s<=1 or not 0<c<1:
            raise ValueError('Invalid conditional value estimate')
        edge=joint_ev(s,s*p,c);conditional=p-c
        if edge<MARGIN or conditional<MARGIN:continue
        budget=balance*min(.02,.25*conditional/(1-c))
        if QTY*c>budget or QTY*c>balance:continue
        candidates.append(dict(o,edge=edge,conditional=conditional,qty=QTY))
    return max(candidates,key=lambda o:(o['edge'],o['side']),default=None)

def replay_joint(rows):
    balance=peak=2000.;available=-math.inf;intents=filled=wins=0;spent=dd=expected=0.;daily=defaultdict(float)
    for r in rows:
        daily[int(r['close']//86400)]+=0.
        if r['at']<=available:continue
        x=choose_fixed(r['options'],balance)
        if not x:continue
        intents+=1;expected+=QTY*x['edge']
        if not x['supported']:continue
        filled+=1;wins+=x['won'];spent+=QTY*x['cost']
        net=QTY*(x['won']-x['cost']);balance+=net;daily[int(r['close']//86400)]+=net
        peak=max(peak,balance);dd=max(dd,peak-balance);available=r['receipt']
    return dict(markets=len(rows),intents=intents,supported=filled,wins=wins,pnl=round(balance-2000,4),
                expected=round(expected,4),spent=round(spent,4),drawdown=round(dd,4),
                positive_days=sum(x>0 for x in daily.values()),daily_net=dict(daily))

def diagnostic(rows):
    records=[]
    for r in rows:
        opts=[]
        for o in r['options']:
            edge=joint_ev(o['s'],o['s']*o['p'],o['cost'])
            if edge>0:opts.append((edge,o['side'],o))
        if not opts:continue
        edge,_,x=max(opts,key=lambda v:v[:2])
        records.append(dict(observed=r['close'],edge=edge,supported=x['supported'],won=x['won'],
                            net=(x['won']-x['cost']) if x['supported'] else 0.))
    def stats(group):
        days=len({int(r['observed']//86400) for r in group})
        return dict(n=len(group),wins=sum(x['won'] for x in group if x['supported']),
            supported=sum(x['supported'] for x in group),days=days,
            net_per_unit=mean(x['net'] for x in group) if group else None,
            mean_expected_joint=mean(x['edge'] for x in group) if group else None,
            interval=paired_ci(group,[x['net'] for x in group]) if days>=5 else None)
    return dict(all=stats(records),supported=stats([x for x in records if x['supported']]))

def fit_models(rows):
    models={}
    for name,n in [('print_reference',8),('book_conditioned',12)]:
        xs=[];ys=[];weights=[];cx=[];cy=[];cw=[]
        for r in rows:
            if not r['options']:continue
            valid=[o for o in r['options'] if o['supported']]
            for o in r['options']:
                xs.append(o['x'][:n]);ys.append(int(o['supported']));weights.append(1/len(r['options']))
            for o in valid:
                cx.append(o['x'][:n]);cy.append(o['won']);cw.append(1/len(valid))
        m=fit_binary(xs,ys,weights);c=fit_binary(cx,cy,cw)
        if m is None or c is None:raise ValueError('Insufficient support or conditional training population')
        models[name]=(n,m,c)
    return models

def probabilities(rows,model):
    n,s,w=model;result=[]
    for r in rows:
        opts=[]
        for o in r['options']:
            x=o['x'][:n]
            opts.append(dict(o,s=predict_binary(s,x),p=predict_binary(w,x)))
        result.append(dict(r,options=opts))
    return result

def quality(rows):
    sb=[];cb=[];error=[];pred=[];actual=[]
    for r in rows:
        opts=r['options']
        if not opts:continue
        sb.append(mean((o['s']-int(o['supported']))**2 for o in opts))
        valid=[o for o in opts if o['supported']]
        if valid:cb.append(mean((o['p']-o['won'])**2 for o in valid))
        es=[joint_ev(o['s'],o['s']*o['p'],o['cost']) for o in opts]
        ys=[(o['won']-o['cost']) if o['supported'] else 0. for o in opts]
        pred.append(mean(es));actual.append(mean(ys));error.append(mean((a-b)**2 for a,b in zip(es,ys)))
    return dict(markets=len(sb),supported_markets=len(cb),support_brier=mean(sb) if sb else None,
                supported_win_brier=mean(cb) if cb else None,joint_net_mse=mean(error) if error else None,
                mean_predicted_joint_net=mean(pred) if pred else None,mean_actual_joint_net=mean(actual) if actual else None)

def evaluate(first,later,manifest,sha,*,freeze=False):
    rows=load_rows(first,later);ix=load_books(manifest,sha,AUGUST_BLOCKS);extra={}
    for path,digest in ((first,SOURCE_SHA),(later,REPLICATION_SHA)):
        for r in checked(path,digest)['data']:
            ticker=r['row']['ticker'];f=r['row']['full']
            if ticker in extra:raise ValueError('Duplicate archive feature')
            extra[ticker]=(r['gap'],r['sigma'],f[8],f[12])
    parts=defaultdict(list);coverage=defaultdict(lambda:dict(markets=0))
    for r in rows:
        part=r['part'];coverage[part]['markets']+=1;row=r['row'];ev=r['evidence'];at=row.checkpoint.timestamp();b=fresh_book_feature(ix,at)
        if b is None:continue
        gap,sigma,vol,age=extra[row.ticker];pre=r['obs'][0]['x'];opts=[]
        for side in ('yes','no'):
            if side not in ev['last']:continue
            o=side_features(pre,b,gap,sigma,vol,age,side,float(ev['last'][side]))
            if o is None:continue
            opts.append(dict(o,supported=supported(ev,side,o['price']),won=int((side=='yes')==bool(row.y))))
        if opts:parts[part].append(dict(close=row.close.timestamp(),receipt=row.receipt.timestamp(),at=at,options=opts))
    minimum={'train':(500,5),'validation':(200,5),'later':(200,4),'replication':(500,7)}
    for p in minimum:
        rr=parts[p];coverage[p].update(matched=len(rr),matched_days=len({int(r['close']//86400) for r in rr}),
            available_sides=sum(len(r['options']) for r in rr),supported_sides=sum(o['supported'] for r in rr for o in r['options']))
    out=dict(scope='Acquisition-conditioned model on reused historical exact print-volume support proxy; no actual fill, order or independent holdout.',
        coverage=dict(coverage),source_snapshots=len(ix[0]),manifest_sha256=sha,
        no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    if any(coverage[p]['matched']<n or coverage[p]['matched_days']<d for p,(n,d) in minimum.items()):
        return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    models=fit_models(parts['train']);out.update(quality={},results={},positive_joint_diagnostic={})
    for p in ('validation','later','replication'):
        out['quality'][p]={};out['results'][p]={};out['positive_joint_diagnostic'][p]={}
        for k,m in models.items():
            rr=probabilities(parts[p],m);out['quality'][p][k]=quality(rr);out['results'][p][k]=replay_joint(rr)
            out['positive_joint_diagnostic'][p][k]=diagnostic(rr)
    return (out,models) if freeze else out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('first','later','manifest','output'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--manifest-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=evaluate(a.first,a.later,a.manifest,a.manifest_sha256)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
