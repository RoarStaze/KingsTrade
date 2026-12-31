"""M67: opening-relative independent BTC perpetual midpoint reference."""
import argparse
import bisect
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
from statistics import mean
import numpy as np
from king_depth_context import AUGUST_BLOCKS,MAX_AGE,expected_hours,stamp,parse_snapshot,paired_brier
from king_fresh_depth import SOURCE_SHA,REPLICATION_SHA,load_rows,positive_diagnostic
from king_checkpoint_replay import replay_single
from king_quote_calibration import CEILING,checked,fit,predicted

def midpoint_index(rows):
    rs=sorted(rows);times=[]
    for t,e,m in rs:
        if not all(math.isfinite(v) for v in (t,e,m)) or not 0<=t-e<=MAX_AGE or t>=CEILING or m<=0 or (times and t==times[-1]):
            raise ValueError('Invalid, duplicate or protected midpoint')
        times.append(t)
    return times,rs

def minute_average(index,end):
    times,rs=index
    if not math.isfinite(end) or end>=CEILING:raise ValueError('Invalid average clock')
    values=[]
    for j in range(12):
        at=end-j*5;i=bisect.bisect_left(times,at)-1
        if i<0 or at-rs[i][1]>MAX_AGE:return None
        values.append(rs[i][2])
    return mean(values)

def reference_design(gap,sigma,perp_return,market_logit):
    if not all(math.isfinite(v) for v in (gap,sigma,perp_return,market_logit)) or sigma<0:
        raise ValueError('Invalid structural proxy input')
    def logit(z):
        p=max(.02,min(.98,.5*(1+math.erf(z/math.sqrt(2)))))
        return math.log(p/(1-p))
    sigma=max(sigma,1e-6)
    usd=logit(gap/(sigma*math.sqrt(480)))
    perp=logit(perp_return/(sigma*math.sqrt(497)))
    return [usd-market_logit,perp-usd]

def reference_features(index,close,checkpoint,gap,sigma,market_logit):
    if close-checkpoint!=480 or close>=CEILING:raise ValueError('Invalid reference horizon')
    opening=minute_average(index,close-902);current=minute_average(index,checkpoint-17)
    if opening is None or current is None:return None
    return reference_design(gap,sigma,math.log(current/opening),market_logit)

def load_midpoints(manifest_path,sha):
    """Revalidate the same raw order-book archive, retaining only midpoint and clocks."""
    import lz4.frame
    p=Path(manifest_path);m=checked(p,sha);out=[]
    if 'https://registry.opendata.aws/aws-public-blockchain/' not in m['source'] or m['blocks']!=[list(b) for b in AUGUST_BLOCKS]:
        raise ValueError('Unexpected source calendar')
    if [r['hour'] for r in m['results']]!=expected_hours(AUGUST_BLOCKS):raise ValueError('Unexpected hourly coverage')
    for r in m['results']:
        if 'error' in r:continue
        h=stamp(r['hour']);name=h.strftime('%Y%m%d-%H')+'.lz4'
        if r['file']!=name:raise ValueError('Unexpected raw file name')
        raw=(p.parent/name).read_bytes()
        if len(raw)!=r['bytes'] or hashlib.sha256(raw).hexdigest()!=r['sha256']:raise ValueError('Raw digest mismatch')
        seen=set();ss=[];mm=[];invalid=0
        for line in lz4.frame.decompress(raw).splitlines():
            try:
                x=json.loads(line);v=parse_snapshot(x,h,seen);ss.append(v)
                b,a=x['raw']['data']['levels']
                mm.append((v[0],v[1],(float(b[0]['px'])+float(a[0]['px']))/2))
            except (ValueError,TypeError,KeyError,IndexError,OverflowError):invalid+=1
        ss.sort()
        if len(ss)!=r['snapshots'] or invalid!=r['invalid'] or ss!=[tuple(x) for x in r['rows']]:
            raise ValueError('Book derivation mismatch')
        out.extend(mm)
    return midpoint_index(out)

def evaluate(first,later,manifest,sha):
    rows=load_rows(first,later)
    extra={}
    for path,digest in ((first,SOURCE_SHA),(later,REPLICATION_SHA)):
        for r in checked(path,digest)['data']:
            ticker=r['row']['ticker'];gap=r['gap'];sigma=r['sigma']
            if ticker in extra or not all(math.isfinite(v) for v in (gap,sigma)) or sigma<0:raise ValueError('Invalid structural metadata')
            extra[ticker]=(gap,sigma)
    ix=load_midpoints(manifest,sha)
    parts=defaultdict(list);coverage=defaultdict(lambda:dict(markets=0))
    for r in rows:
        p=r['part'];coverage[p]['markets']+=1;o=r['obs'][0];row=r['row'];gap,sigma=extra[row.ticker]
        f=reference_features(ix,row.close.timestamp(),row.checkpoint.timestamp(),gap,sigma,o['x'][0])
        if f is None:continue
        parts[p].append(dict(r,obs=[dict(o,x=o['x']+f)]))
    for p in ('train','validation','later','replication'):
        coverage[p].update(matched=len(parts[p]),matched_days=len({int(r['close']//86400) for r in parts[p]}))
    out=dict(scope='Independent perpetual price proxy, not BRTI; previously studied historical targets and prints only. No actual fills or independent holdout.',
        coverage=dict(coverage),source_snapshots=len(ix[0]),manifest_sha256=sha,
        no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    minimum={'train':(500,5),'validation':(200,5),'later':(200,4),'replication':(500,7)}
    if any(coverage[p]['matched']<n or coverage[p]['matched_days']<d for p,(n,d) in minimum.items()):
        return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    models={'raw':None,'print_anchor':fit(parts['train'],4),'usd_reference':fit(parts['train'],5),'perp_reference':fit(parts['train'],6)}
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
        out['paired_brier'][p]=paired_brier(rs,lambda o:predicted(o,models['usd_reference']),lambda o:predicted(o,models['perp_reference']))
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('first','later','manifest','output'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--manifest-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=evaluate(a.first,a.later,a.manifest,a.manifest_sha256)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
