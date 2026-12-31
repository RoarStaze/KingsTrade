"""M66: matched two-checkpoint print and independent book-pressure study."""
import argparse
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from king_depth_context import JULY_PAIRED_BLOCKS,load_books,paired_brier
from king_fresh_depth import fresh_design,fresh_book_feature,positive_diagnostic
from king_checkpoint_replay import replay,validate_evidence,SOURCE_SHA,HORIZONS,MODES
from king_quote_calibration import checked,fit,predicted,CEILING

def utc(day):return datetime(2026,7,day,tzinfo=timezone.utc)

def partition(close,receipt):
    if (close.tzinfo is None or receipt.tzinfo is None or not close<receipt or receipt.timestamp()>=CEILING
        or not utc(1)<=close<utc(21)):
        raise ValueError('Invalid or protected paired market')
    for lo,hi,p in ((utc(1),utc(11),'train'),(utc(11),utc(15),'validation'),(utc(15),utc(21),'later')):
        if lo<=close<hi:
            return None if p!='later' and receipt>=hi-timedelta(minutes=30) else p
    raise ValueError('Unexpected paired market date')

def horizon_design(item,h):
    if h not in HORIZONS:raise ValueError('Unsupported horizon')
    f=fresh_design(item['row'],item['stale'])
    return f+[f[0]*(1 if h==480 else -1)]

def decode_pair(pair):
    if len(pair)!=2:raise ValueError('Expected paired checkpoints')
    out=[]
    for item,h in zip(pair,HORIZONS):
        r=item['row'];c,t,s=(datetime.fromisoformat(r[k]) for k in ('close','checkpoint','receipt'))
        if (c-t!=timedelta(seconds=h) or type(r['y']) is not int or r['y'] not in (0,1)
            or not 0<Decimal(r['bid'])<=Decimal(r['ask'])<1):
            raise ValueError('Invalid paired checkpoint')
        part=partition(c,s);validate_evidence(item['evidence'])
        row=SimpleNamespace(ticker=r['ticker'],close=c,checkpoint=t,receipt=s,y=r['y'])
        out.append(dict(row=row,part=part,evidence=item['evidence'],obs=dict(p=r['p'],x=horizon_design(item,h))))
    a,b=[x['row'] for x in out]
    if (a.ticker,a.close,a.receipt,a.y)!=(b.ticker,b.close,b.receipt,b.y) or a.checkpoint>=b.checkpoint:
        raise ValueError('Inconsistent paired market')
    return out

def run(archive,manifest,sha):
    obj=checked(archive,SOURCE_SHA)
    if obj['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected paired archive')
    pairs=[decode_pair(p) for _,day in sorted(obj['days'].items()) for p in day['data']]
    if len(pairs)!=1892 or len({p[0]['row'].ticker for p in pairs})!=1892 or len({p[0]['row'].close for p in pairs})!=1892:
        raise ValueError('Unexpected paired universe')
    ix=load_books(manifest,sha,JULY_PAIRED_BLOCKS)
    parts=defaultdict(list);coverage=defaultdict(lambda:dict(markets=0))
    for pair in sorted(pairs,key=lambda a:a[0]['row'].close):
        a=pair[0];p=a['part']
        if p is None:continue
        coverage[p]['markets']+=1;obs=[]
        for x in pair:
            f=fresh_book_feature(ix,x['row'].checkpoint.timestamp())
            if f is None:break
            o=x['obs'];obs.append(dict(o,x=o['x']+f))
        if len(obs)!=2:continue
        parts[p].append(dict(pair=pair,close=a['row'].close.timestamp(),y=a['row'].y,obs=obs))
    minimum={'train':(500,5),'validation':(200,4),'later':(400,5)}
    for p in minimum:
        coverage[p].update(matched=len(parts[p]),matched_days=len({int(r['close']//86400) for r in parts[p]}))
    out=dict(scope='New external BTC depth joined to previously studied paired checkpoint and print archives; no independent outcome holdout, actual fill or live trading.',
        coverage=dict(coverage),source_snapshots=len(ix[0]),manifest_sha256=sha,
        no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    if any(coverage[p]['matched']<n or coverage[p]['matched_days']<d for p,(n,d) in minimum.items()):
        return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    models={'raw':None,'print_anchor':fit(parts['train'],5),'book_pressure':fit(parts['train'],9)}
    out.update(models={k:None if v is None else [v[0].tolist(),v[1].tolist()] for k,v in models.items()},
               quality={},paired_brier={},results={},positive_edge_diagnostic={})
    for p in ('validation','later'):
        rs=parts[p];y=np.asarray([r['y'] for r in rs])
        pairs=[tuple((x['row'],None,None,None,x['evidence']) for x in r['pair']) for r in rs]
        probabilities={k:{str(h):np.asarray([predicted(r['obs'][i],m) for r in rs]) for i,h in enumerate(HORIZONS)}
                       for k,m in models.items()}
        out['quality'][p]={};out['results'][p]={};out['paired_brier'][p]={};out['positive_edge_diagnostic'][p]={}
        for k,m in models.items():
            out['quality'][p][k]={};out['positive_edge_diagnostic'][p][k]={}
            for i,h in enumerate(HORIZONS):
                probs=probabilities[k][str(h)];q=np.clip(probs,1e-15,1-1e-15)
                out['quality'][p][k][str(h)]=dict(accuracy=float(np.mean((probs>=.5)==y)),
                    brier=float(np.mean((probs-y)**2)),log_loss=float(np.mean(-(y*np.log(q)+(1-y)*np.log1p(-q)))))
                subset=[dict(r['pair'][i],obs=[r['obs'][i]]) for r in rs]
                out['positive_edge_diagnostic'][p][k][str(h)]=positive_diagnostic(subset,lambda o:predicted(o,m))
            out['results'][p][k]={mode:replay(pairs,probabilities[k],indices) for mode,indices in MODES.items()}
        for i,h in enumerate(HORIZONS):
            subset=[dict(r,obs=[r['obs'][i]]) for r in rs]
            out['paired_brier'][p][str(h)]=paired_brier(subset,lambda o:predicted(o,models['print_anchor']),lambda o:predicted(o,models['book_pressure']))
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','manifest','output'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--manifest-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.archive,a.manifest,a.manifest_sha256)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
