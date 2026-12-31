"""M95: independent lagged aggregate BTC mark/open-interest research."""
import argparse,math,json,hashlib
from datetime import date,timedelta
from pathlib import Path
from king_debit_cap import resized,replay
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_paired_calendar import ALT_FIT,ALT_CAL,ALT_BLOCKS
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_paired_calibration import positive_supported,correction,adjusted
from king_joint_depth import probabilities,quality,diagnostic
from king_common_dynamics import fit,paired

DAYS=[(date(2026,6,30)+timedelta(days=i)).isoformat() for i in range(21)]
BASE='https://aws-public-blockchain.s3.us-east-2.amazonaws.com/v1.1/lighter/core/mainnet/open_interest_hourly'
def load_context(p,sha):
    import pyarrow.parquet as pq
    m=checked(p,sha)
    if m['source']!='https://registry.opendata.aws/aws-public-blockchain/' or m['path']!=BASE or [r['day'] for r in m['days']]!=DAYS:raise ValueError('Unexpected data identity or calendar')
    result={};files=0
    for r in m['days']:
        if 'error' in r:continue
        if r['file']!=r['day']+'.parquet':raise ValueError('Invalid file identity')
        raw=p.parent/r['file']
        if raw.stat().st_size!=r['bytes'] or hashlib.sha256(raw.read_bytes()).hexdigest()!=r['sha256']:raise ValueError('Unverified archive object')
        tab=pq.read_table(raw,columns=['hour','symbol','open_interest','mark_price'],filters=[('symbol','=','BTC')])
        files+=1
        for v in tab.to_pylist():
            t=v['hour'];oi=v['open_interest'];price=v['mark_price']
            if t.tzinfo is None or t.date().isoformat()!=r['day'] or t.timestamp()%3600 or v['symbol']!='BTC' or not math.isfinite(oi) or not math.isfinite(price) or invalid_oi(oi,price) or t.timestamp() in result:raise ValueError('Invalid aggregate BTC context')
            result[t.timestamp()]=(price,oi)
    return result,files
def invalid_oi(oi,price):return oi<=0 or price<=0
def context_features(ix,at):
    q=math.floor(at/3600)*3600-7200
    hours=[ix.get(q-i*3600) for i in (0,1,2,3)]
    if any(h is None for h in hours):return None
    a,b,_,d=hours
    r1=math.log(a[0]/b[0]);r3=math.log(a[0]/d[0])
    s1=math.copysign(1,r1) if r1 else 0;s3=math.copysign(1,r3) if r3 else 0
    return [r1,r3,s1*math.log(a[1]/b[1]),s3*math.log(a[1]/d[1])]
def run(root,path,sha):
    ix,files=load_context(path,sha)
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
    out=dict(scope='Lagged hourly independent aggregate BTC mark/open-interest context on reused July support proxy; no actual fills, independent holdout or orders.',source_sha=sha,source_files=files,context_hours=len(ix),matched=len(matched),total=len(orig),calendars={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for name,fit_cut,cal_cut,blocks in (('original','2026-07-08','2026-07-12',(('2026-07-12','2026-07-16'),('2026-07-16','2026-07-21'))),('alternate',ALT_FIT,ALT_CAL,ALT_BLOCKS)):
        a,b=ts(fit_cut),ts(cal_cut);train=[x for x in matched if eligible(x,a)];cal=[x for x in matched if a<=x[0]['close']<b and eligible(x,b)]
        v=dict(train=len(train),calibration=len(cal),blocks={});out['calendars'][name]=v
        if len(train)<500 or days(train)<7 or len(cal)<200 or days(cal)<4:v['qualification']='INSUFFICIENT_MATCHED_COVERAGE';continue
        tr=[x for x in extended(train) if x['options']];ca=extended(cal);models={k:fit(tr,n) for k,n in (('base',8),('external',12))}
        shifts={k:correction(positive_supported(probabilities(ca,m))) for k,m in models.items()};v['intercepts']=shifts
        for lo,hi in blocks:
            target=[x for x in matched if ts(lo)<=x[0]['close']<ts(hi)]
            if len(target)<200 or days(target)<4:v['blocks'][lo]=dict(qualification='INSUFFICIENT_MATCHED_COVERAGE',matched=len(target));continue
            rows=extended(target);pred={k:probabilities(rows,m) for k,m in models.items()}
            for k,s in shifts.items():
                if s is not None:pred[k+'_corrected']=adjusted(pred[k],s)
            v['blocks'][lo]=dict(matched=len(rows),results={k:replay(r) for k,r in pred.items()},quality={k:quality(r) for k,r in pred.items()},diagnostic={k:diagnostic(r) for k,r in pred.items()},paired=paired(pred['base'],pred['external']))
            print(name,lo,shifts,{k:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected')} for k,v in v['blocks'][lo]['results'].items()},flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive-root','manifest','output'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--manifest-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external report path')
    report=run(a.archive_root,a.manifest,a.manifest_sha256)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
