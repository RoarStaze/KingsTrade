"""M116: offline explicit-symbol independent historical source validation."""
import argparse,json,hashlib
from datetime import datetime,timedelta,timezone
from pathlib import Path
import numpy as np
from king_quote_calibration import checked
from king_micro_context import features
SOURCE='https://registry.opendata.aws/aws-public-blockchain/'
BASE='https://aws-public-blockchain.s3.us-east-2.amazonaws.com/v1.1/hyperliquid/parquet/fills'
COLS=['coin','time','block_time','px','sz','crossed','side','tid']
FIELDS=('event_ms','source_us','price_int','size_int','sign','tid')
START=datetime(2026,6,30,23,tzinfo=timezone.utc)
HOURS=[START+timedelta(hours=i) for i in range(25)]

def validate_hour(d,start,count):
    if len(d)!=6 or any(x.ndim!=1 or x.dtype.kind!='i' or len(x)!=count for x in d) or count<=0:raise ValueError('Invalid projected arrays')
    a,b,p,z,s,tid=d
    if np.any((a<start)|(a>=start+3600000)) or np.any((b<a*1000)|(b-a*1000>30000000)) or np.any(b[1:]<b[:-1]) or np.any((p<=0)|(z<=0)|~np.isin(s,[-1,1])):raise ValueError('Invalid projected source event')
    if len(np.unique(tid))!=count:raise ValueError('Duplicate taker trade IDs')

def load_hours(path,sha,hours=HOURS):
    d=checked(path,sha)
    if d['source']!=SOURCE or d['projection']!=COLS or d['source_clock']!='block_time proxy, not receipt':raise ValueError('Unexpected source projection')
    if [r['hour'] for r in d['hours']]!=[h.strftime('%Y-%m-%d-%H') for h in hours]:raise ValueError('Unexpected fixed hour calendar')
    out={};seen=set()
    for r,h in zip(d['hours'],hours):
        if 'error' in r:continue
        tag=h.strftime('%Y-%m-%d-%H');expected=f'{BASE}/date={h.date()}/node_fills_by_block-{h.hour:02d}.parquet'
        if r['object']!=expected or r['file']!=tag+'.npz' or not r['etag'] or r['object_size']<=0:raise ValueError('Unexpected object identity')
        f=path.parent/r['file']
        with f.open('rb') as q:
            if hashlib.file_digest(q,'sha256').hexdigest()!=r['file_sha']:raise ValueError('Unverified projected archive')
        with np.load(f,allow_pickle=False) as q:
            if set(q.files)!=set(FIELDS):raise ValueError('Unexpected projected columns')
            x=tuple(q[k] for k in FIELDS)
        validate_hour(x,int(h.timestamp()*1000),r['valid'])
        ids=set(x[-1].tolist())
        if ids&seen:raise ValueError('Cross-hour duplicate trade IDs')
        seen|=ids;out[tag]=x[:-1]
    return out,len(seen)

def features_at(blocks,at):
    t=datetime.fromtimestamp(at-17,timezone.utc);h=t.replace(minute=0,second=0,microsecond=0)
    x=blocks.get(h.strftime('%Y-%m-%d-%H'))
    if x is None:return None
    if (t-h).total_seconds()<100:
        prev=blocks.get((h-timedelta(hours=1)).strftime('%Y-%m-%d-%H'))
        if prev is None:return None
        x=tuple(np.concatenate((a,b)) for a,b in zip(prev,x))
        order=np.argsort(x[1],kind='stable');x=tuple(v[order] for v in x)
    return features(x,at)

def run(path,sha):
    blocks,total=load_hours(path,sha)
    coverage={}
    for j in range(96):
        close=datetime(2026,7,1,tzinfo=timezone.utc)+timedelta(minutes=15*j)
        coverage[close.isoformat()]=features_at(blocks,close.timestamp()-240) is not None
    return dict(manifest_sha=sha,source_hours=len(blocks),valid_trades=total,coverage=coverage,matched=sum(coverage.values()),total=len(coverage),scope='Source readiness only: fixed time grid, no settlement labels, profit or actual orders.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True);p.add_argument('--manifest-sha256',required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private report required')
    r=run(a.manifest,a.manifest_sha256)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
    print(r['source_hours'],r['valid_trades'],r['matched'])
if __name__=='__main__':main()
