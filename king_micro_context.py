"""M107: independent causal trade microstructure context research."""
import argparse,math,json,hashlib
from datetime import date,timedelta,datetime,timezone
from pathlib import Path
from king_debit_cap import resized,replay
import numpy as np
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_paired_calendar import ALT_FIT,ALT_CAL,ALT_BLOCKS
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_paired_calibration import positive_supported,correction,adjusted
from king_joint_depth import probabilities,quality,diagnostic
from king_common_dynamics import fit,paired

DAYS=[(date(2026,6,30)+timedelta(days=i)).isoformat() for i in range(21)]
BASE='https://aws-public-blockchain.s3.us-east-2.amazonaws.com/v1.1/lighter/core/mainnet/trades'
SOURCE='https://registry.opendata.aws/aws-public-blockchain/'
COLS=['market_id','timestamp','transaction_time','price','size','is_maker_ask','trade_type','id']
FIELDS=('event_ms','source_us','price_int','size_int','sign')

def load_context(p,sha,identity,identity_sha,*,expected_days=DAYS):
    m=checked(p,sha);i=checked(identity,identity_sha)
    for v in (m,i):
        if v['source']!=SOURCE or v['path']!=BASE or [r['day'] for r in v['results']]!=list(expected_days):
            raise ValueError('Unexpected source identity or calendar')
    if m['columns']!=COLS or m['identity_pilot_sha']!='3bb7cb9740534cdf9467623651b622e4face3b25ca6d21c7d21964ab84a15720':
        raise ValueError('Unexpected source projection')
    out={}
    for r,proof in zip(m['results'],i['results']):
        if 'error' in r or 'error' in proof:continue
        if proof.get('status')!='UNIQUE_INFERRED_MATCH' or len(proof.get('hits',[]))!=1:continue
        hit=proof['hits'][0]
        if hit['market_id']!=1 or hit['scale_power']!=1 or hit['matched_hours']<20 or hit['median_rel_error']>.005:continue
        if r['object_size']!=proof['object_size'] or r['etag']!=proof['etag'] or not r['etag']:
            raise ValueError('Source object identity mismatch')
        if r['matched_hours']<20 or r['median_rel_error']>.005 or r['file']!=r['day']+'-btc-micro.npz':
            raise ValueError('Unexpected archive identity')
        path=p.parent/r['file']
        with path.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=r['file_sha']:raise ValueError('Unverified projected object')
        with np.load(path,allow_pickle=False) as ar:
            if set(ar.files)!=set(FIELDS):raise ValueError('Unexpected projected columns')
            d=tuple(ar[x] for x in FIELDS)
        a,b,q,z,s=d;start=int(datetime.fromisoformat(r['day']).replace(tzinfo=timezone.utc).timestamp()*1000)
        if any(x.ndim!=1 or x.dtype.kind!='i' or len(x)!=r['valid'] for x in d) or not len(a) or np.any((a<start)|(a>=start+86400000)) or np.any((b<a*1000)|(b-a*1000>30000000)) or np.any(b[1:]<b[:-1]) or np.any((q<=0)|(z<=0)|~np.isin(s,[-1,1])):
            raise ValueError('Invalid projected time/price/size evidence')
        out[r['day']]=d
    return out,len(out)

def features(d,at):
    # The external transaction clock is a source-availability proxy, not a user receipt.
    a,b,p,z,s=d
    cutoff=int(round((at-17)*1000000))
    def price(t):
        hi=int(np.searchsorted(b,t,side='left'));lo=int(np.searchsorted(b,t-10000000,side='left'))
        valid=np.flatnonzero((a[lo:hi]*1000>=t-10000000)&(a[lo:hi]*1000<t))
        if not len(valid):return None
        # Most recent event among already source-available rows; latest source order breaks ties.
        seq=a[lo:hi][valid];j=valid[np.flatnonzero(seq==seq.max())[-1]]
        return float(p[lo+j])
    now=price(cutoff)
    if now is None:return None
    ret=[];imb=[]
    hi=int(np.searchsorted(b,cutoff,side='left'))
    for sec in (5,30,60):
        t=cutoff-sec*1000000;old=price(t)
        if old is None:return None
        lo=int(np.searchsorted(b,t,side='left'))
        mask=(a[lo:hi]*1000>=t)&(a[lo:hi]*1000<cutoff)
        sizes=z[lo:hi][mask].astype(float)
        if not len(sizes) or sizes.sum()<=0:return None
        ret.append(math.log(now/old));imb.append(float(np.dot(sizes,s[lo:hi][mask])/sizes.sum()))
    return ret+imb

def context_features(ix,at):
    t=datetime.fromtimestamp(at-17,timezone.utc)
    # At a day boundary allow causal events from both audited source days.
    day=t.date().isoformat();d=ix.get(day)
    if d is None:return None
    midnight=t.replace(hour=0,minute=0,second=0,microsecond=0)
    if (t-midnight).total_seconds()<100:
        prev=ix.get((t.date()-timedelta(days=1)).isoformat())
        if prev is None:return None
        d=tuple(np.concatenate((x,y)) for x,y in zip(prev,d))
        order=np.argsort(d[1],kind='stable');d=tuple(x[order] for x in d)
    return features(d,at)
def run(root,path,sha,identity,identity_sha):
    ix,files=load_context(path,sha,identity,identity_sha)
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    matched=[];features={}
    for pair in orig:
        f=context_features(ix,pair[1]['at'])
        if f is not None:matched.append(pair);features[pair[1]['close']]=f
    def extended(rows):
        out=[]
        for x in rows:
            a=resized(x[1],ev[x[1]['close']],'centicent')
            f=features[a['close']]
            a['options']=[dict(o,x=o['x']+[z*(1 if o['side']=='yes' else -1) for z in f]) for o in a['options']]
            out.append(a)
        return out
    out=dict(scope='Independent inferred BTC trade microstructure (source-clock proxy) on reused July support proxy; no actual fills, independent holdout or orders.',source_sha=sha,identity_sha=identity_sha,source_files=files,context_days=len(ix),included_days=sorted(ix),excluded_days=[day for day in DAYS if day not in ix],matched=len(matched),total=len(orig),excluded_markets=len(orig)-len(matched),calendars={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for name,fit_cut,cal_cut,blocks in (('original','2026-07-08','2026-07-12',(('2026-07-12','2026-07-16'),('2026-07-16','2026-07-21'))),('alternate',ALT_FIT,ALT_CAL,ALT_BLOCKS)):
        a,b=ts(fit_cut),ts(cal_cut);train=[x for x in matched if eligible(x,a)];cal=[x for x in matched if a<=x[0]['close']<b and eligible(x,b)]
        v=dict(train=len(train),train_days=days(train),calibration=len(cal),calibration_days=days(cal),blocks={});out['calendars'][name]=v
        if len(train)<500 or days(train)<7 or len(cal)<200 or days(cal)<4:v['qualification']='INSUFFICIENT_MATCHED_COVERAGE';continue
        tr=[x for x in extended(train) if x['options']];ca=extended(cal);models={k:fit(tr,n) for k,n in (('base',8),('external',14))}
        shifts={k:correction(positive_supported(probabilities(ca,m))) for k,m in models.items()};v['intercepts']=shifts
        for lo,hi in blocks:
            target=[x for x in matched if ts(lo)<=x[0]['close']<ts(hi)]
            if len(target)<200 or days(target)<4:v['blocks'][lo]=dict(qualification='INSUFFICIENT_MATCHED_COVERAGE',matched=len(target),target_days=days(target));continue
            rows=extended(target);pred={k:probabilities(rows,m) for k,m in models.items()}
            for k,s in shifts.items():
                if s is not None:pred[k+'_corrected']=adjusted(pred[k],s)
            v['blocks'][lo]=dict(matched=len(rows),results={k:replay(r) for k,r in pred.items()},quality={k:quality(r) for k,r in pred.items()},diagnostic={k:diagnostic(r) for k,r in pred.items()},paired=paired(pred['base'],pred['external']))
            print(name,lo,shifts,{k:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected')} for k,v in v['blocks'][lo]['results'].items()},flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive-root','manifest','identity','output'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--manifest-sha256',required=True)
    p.add_argument('--identity-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external report path')
    report=run(a.archive_root,a.manifest,a.manifest_sha256,a.identity,a.identity_sha256)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
