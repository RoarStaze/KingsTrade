"""M65: independent BTC depth before actual historical pre-checkpoint prints."""
import argparse
import bisect
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import json
import math
from pathlib import Path
from statistics import mean
from types import SimpleNamespace
import numpy as np
from king_depth_context import AUGUST_BLOCKS,MAX_AGE,load_books,paired_brier
from king_checkpoint_replay import replay_single,validate_evidence
from king_quote_calibration import checked,fit,predicted,CEILING
from structural import paired_ci
from paper import fee

SOURCE_SHA='f2b241b1c0cb8bb6606ad9adc2eda1b269ca5d91a7262eab19ea047274d1b3f4'
REPLICATION_SHA='2726e64d5eb8b5496302218fcc5809dcfc4442321f61ad1f8691cec6939a23f6'
LAG=17

def fresh_book_feature(index,at):
    if not math.isfinite(at) or at%60!=0 or at>=CEILING:raise ValueError('Invalid decision time')
    times,rs=index
    def latest(c):
        i=bisect.bisect_left(times,c)-1
        return None if i<0 or c-rs[i][1]>MAX_AGE else rs[i]
    a=latest(at-LAG);b=latest(at-LAG-60)
    if a is None or b is None:return None
    return [a[2],a[3],a[4],a[3]-b[3]]

def fresh_design(r,stale):
    p=r['p'];f=r['full']
    if (len(f)!=28 or len(r['market'])!=5 or list(f[:5])!=list(r['market'])
        or not all(math.isfinite(x) for x in f) or not 0<p<1 or not 0<stale<1
        or not 0<=f[12]<=5 or not -1<=f[7]<=1):
        raise ValueError('Invalid normalized print anchor')
    q=max(.001,min(.999,p));z=math.log(q/(1-q))
    if abs(f[5]-z)>1e-9 or abs(f[6]-(p-stale))>1e-9:
        raise ValueError('Inconsistent print anchor features')
    return [z,p-stale,f[7],f[10]]

def utc(day):return datetime(2026,8,day,tzinfo=timezone.utc)
def partition(close,receipt):
    if (close.tzinfo is None or receipt.tzinfo is None or not close<receipt
        or receipt.timestamp()>=CEILING or not utc(1)<=close<datetime(2026,9,1,tzinfo=timezone.utc)):
        raise ValueError('Invalid or protected archive timestamp')
    for lo,hi,p in ((utc(1),utc(13),'train'),(utc(13),utc(19),'validation'),
                    (utc(19),utc(23),'later'),(utc(23),datetime(2026,8,31,tzinfo=timezone.utc),'replication')):
        if lo<=close<hi:
            if p!='replication' and receipt>=hi-timedelta(minutes=30):return None
            return p
    raise ValueError('Unexpected archive date')

def load_rows(first,later):
    rows=[];seen=set();closes=set()
    for path,sha,policy,count,lo,hi in ((first,SOURCE_SHA,'BTC480_PUBLIC_JOINT_SUPPORT_V1',2082,utc(1),utc(23)),
        (later,REPLICATION_SHA,'BTC480_FROZEN_AUGUST_REPLICATION_V1',759,utc(23),utc(31))):
        obj=checked(path,sha)
        if obj['policy']!=policy or len(obj['data'])!=count or set(obj['evidence'])!={x['row']['ticker'] for x in obj['data']}:
            raise ValueError('Unexpected archive or evidence universe')
        for item in obj['data']:
            r=item['row'];c,t,s=(datetime.fromisoformat(r[k]) for k in ('close','checkpoint','receipt'))
            if (not lo<=c<hi or c-t!=timedelta(seconds=480) or type(r['y']) is not int or r['y'] not in (0,1)
                or c in closes or r['ticker'] in seen or not 0<Decimal(r['bid'])<=Decimal(r['ask'])<1):
                raise ValueError('Invalid market or envelope')
            seen.add(r['ticker']);closes.add(c);part=partition(c,s)
            ev=obj['evidence'][r['ticker']];validate_evidence(ev)
            f=fresh_design(r,item['stale'])
            if part is not None:
                row=SimpleNamespace(ticker=r['ticker'],close=c,checkpoint=t,receipt=s,y=r['y'])
                rows.append(dict(row=row,evidence=ev,close=c.timestamp(),y=r['y'],part=part,obs=[dict(p=r['p'],x=f)]))
    return sorted(rows,key=lambda a:a['close'])

def positive_diagnostic(rs,predict):
    """Descriptive per-unit positive edge, not the King 5pp entry policy."""
    records=[]
    for r in rs:
        row=r['row'];ev=r['evidence'];p=predict(r['obs'][0]);options=[]
        for side,prob in (('yes',p),('no',1-p)):
            if side not in ev['last']:continue
            price=round(float(ev['last'][side])+.01,4)
            if not 0<price<1:continue
            cost=price+fee(10,price)/10
            if prob>cost:options.append((prob-cost,side,price,cost))
        if not options:continue
        edge,side,price,cost=max(options);won=int((side=='yes')==bool(row.y))
        volume=sum((Decimal(q) for p,q in ev['post'][side] if Decimal(p)<=Decimal(str(price))),Decimal(0))
        records.append(dict(observed=row.close.timestamp(),won=won,net=won-cost,edge=edge,supported=volume>=10))
    def summary(group):
        days=len({int(r['observed']//86400) for r in group})
        return dict(n=len(group),wins=sum(r['won'] for r in group),days=days,
            net_per_unit=mean(r['net'] for r in group) if group else None,
            mean_estimated_edge=mean(r['edge'] for r in group) if group else None,
            interval=paired_ci(group,[r['net'] for r in group]) if days>=5 else None)
    return dict(all=summary(records),supported=summary([r for r in records if r['supported']]))

def evaluate(first,later,manifest,manifest_sha):
    rows=load_rows(first,later);ix=load_books(manifest,manifest_sha,AUGUST_BLOCKS)
    parts=defaultdict(list);coverage=defaultdict(lambda:dict(markets=0))
    for r in rows:
        p=r['part'];coverage[p]['markets']+=1;f=fresh_book_feature(ix,r['row'].checkpoint.timestamp())
        if f is None:continue
        o=r['obs'][0];parts[p].append(dict(r,obs=[dict(o,x=o['x']+f)]))
    for p in ('train','validation','later','replication'):
        coverage[p].update(matched=len(parts[p]),matched_days=len({int(r['close']//86400) for r in parts[p]}))
    out=dict(scope='New external BTC depth covariates joined to previously studied historical target and public-print archives. Print-volume support is not a fill or actual return. No independent outcome holdout.',
        coverage=dict(coverage),source_snapshots=len(ix[0]),manifest_sha256=manifest_sha,
        no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    minimum={'train':(500,5),'validation':(200,5),'later':(200,4),'replication':(500,7)}
    if any(coverage[p]['matched']<n or coverage[p]['matched_days']<d for p,(n,d) in minimum.items()):
        return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    models={'raw':None,'print_anchor':fit(parts['train'],4),'book_pressure':fit(parts['train'],8)}
    out.update(models={k:None if v is None else [v[0].tolist(),v[1].tolist()] for k,v in models.items()},
        quality={},paired_brier={},results={},positive_edge_diagnostic={})
    for p in ('validation','later','replication'):
        rs=parts[p];y=np.array([r['y'] for r in rs]);rows=[(r['row'],None,None,None,r['evidence']) for r in rs]
        out['quality'][p]={};out['results'][p]={};out['positive_edge_diagnostic'][p]={}
        for k,m in models.items():
            ps=np.array([predicted(r['obs'][0],m) for r in rs]);q=np.clip(ps,1e-15,1-1e-15)
            out['quality'][p][k]=dict(accuracy=float(np.mean((ps>=.5)==y)),brier=float(np.mean((ps-y)**2)),
                log_loss=float(np.mean(-(y*np.log(q)+(1-y)*np.log1p(-q)))))
            out['results'][p][k]=replay_single(rows,ps)
            out['positive_edge_diagnostic'][p][k]=positive_diagnostic(rs,lambda o:predicted(o,m))
        out['paired_brier'][p]=paired_brier(rs,lambda o:predicted(o,models['print_anchor']),lambda o:predicted(o,models['book_pressure']))
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('first','later','manifest','output'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--manifest-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    result=evaluate(a.first,a.later,a.manifest,a.manifest_sha256)
    with out.open('x') as f:json.dump(result,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
