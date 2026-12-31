"""M86: quote-aligned independent four-minute BTC reference research."""
import argparse,math,json,hashlib
from collections import defaultdict
from pathlib import Path
from king_depth_context import EARLIER_BLOCKS,expected_hours,stamp,parse_snapshot,partition
from king_perp_reference import midpoint_index,minute_average
from king_quote_calibration import checked,ROWS_SHA,QUOTES_SHA,market_windows
from king_quote_conditioned import feature
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,replay_joint,quality,diagnostic

def load_midpoint_archive(path,sha):
    import lz4.frame
    m=checked(path,sha)
    if m['source']!='https://registry.opendata.aws/aws-public-blockchain/' or m['blocks']!=[list(x) for x in EARLIER_BLOCKS] or [r['hour'] for r in m['results']]!=expected_hours(EARLIER_BLOCKS):raise ValueError('Unexpected fixed source')
    raw_count=valid_count=invalid_count=0;out=[]
    for r in m['results']:
        if 'error' in r:continue
        h=stamp(r['hour']);name=h.strftime('%Y%m%d-%H')+'.lz4'
        if name!=r['file']:raise ValueError('Unexpected raw object identity')
        raw=(path.parent/name).read_bytes()
        if len(raw)!=r['bytes'] or hashlib.sha256(raw).hexdigest()!=r['sha256']:raise ValueError('Raw digest mismatch')
        raw_count+=1;seen=set()
        for line in lz4.frame.decompress(raw).splitlines():
            try:
                x=json.loads(line);v=parse_snapshot(x,h,seen)
                b,a=x['raw']['data']['levels'];out.append((v[0],v[1],(float(b[0]['px'])+float(a[0]['px']))/2));valid_count+=1
            except (ValueError,TypeError,KeyError,IndexError,OverflowError):invalid_count+=1
    return midpoint_index(out),dict(hours=raw_count,valid=valid_count,invalid=invalid_count)

def ref_features(ix,row,at):
    close=row['observed']+480
    if close-at!=240 or len(row['x'])!=8 or not math.isfinite(row['x'][2]) or row['x'][2]<0:raise ValueError('Invalid 240s reference')
    # Each mean uses strictly earlier event and recorder observations on a five-second grid.
    op=minute_average(ix,close-902);later=minute_average(ix,at-62);prior=minute_average(ix,row['observed']-62)
    if any(v is None for v in (op,later,prior)):return None
    sd=max(row['x'][2],1e-9)
    return [max(-8.,min(8.,math.log(later/op)/(sd*math.sqrt(5)))),max(-8.,min(8.,math.log(later/prior)/(sd*math.sqrt(4))))]

def run(rows_path,quotes_path,path,sha):
    ix,source=load_midpoint_archive(path,sha)
    rows=checked(rows_path,ROWS_SHA);q=checked(quotes_path,QUOTES_SHA)
    if len(rows)!=6499 or len(q)!=6499 or len({r['ticker'] for r in rows})!=6499 or set(q)!={r['ticker'] for r in rows}:raise ValueError('Unexpected universe')
    parts=defaultdict(list);cov=defaultdict(lambda:dict(markets=0,quote=0,matched=0))
    for r in sorted(rows,key=lambda r:r['observed']):
        close=r['observed']+480;part=partition(close,r['settled'],EARLIER_BLOCKS)
        if part is None:continue
        cov[part]['markets']+=1
        w=market_windows(r,q[r['ticker']]);o=next((x for x in w['obs'] if x['h']==4),None)
        if o is None:continue
        v=feature(r,o,240)
        if v is None:continue
        cov[part]['quote']+=1
        f=ref_features(ix,r,o['at'])
        if f is None:continue
        for x in v['options']:
            sign=1 if x['side']=='yes' else -1
            x['x']=x['x'][:5]+[sign*z for z in f]
        parts[part].append(v);cov[part]['matched']+=1
    for part in ('train','validation','test'):cov[part]['days']=len({int(x['close']//86400) for x in parts[part]})
    out=dict(scope='Four-minute lagged quote + independent quote-aligned BTC perpetual reference, not official BRTI/current executable ask, reused outcomes and quote proxy only.',source=source,source_sha=sha,coverage=dict(cov),results={},quality={},diagnostic={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    if any(cov[p]['matched']<n or cov[p]['days']<days for p,n,days in (('train',500,7),('validation',200,5),('test',200,5))):return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    a=fit(parts['train'],5);b=fit(parts['train'],7)
    for p in ('validation','test'):
        x,y=probabilities(parts[p],a),probabilities(parts[p],b)
        out['results'][p]=dict(quote=replay_joint(x),reference=replay_joint(y))
        out['quality'][p]=dict(quote=quality(x),reference=quality(y))
        out['diagnostic'][p]=dict(quote=diagnostic(x),reference=diagnostic(y))
        out['paired'][p]=paired(x,y)
        print(p,cov[p],{k:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected')} for k,v in out['results'][p].items()},out['paired'][p],flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('rows','quotes','manifest','output'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--manifest-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.rows,a.quotes,a.manifest,a.manifest_sha256)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
