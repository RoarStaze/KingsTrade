"""M120: local-only synthetic-pretrained forecast features, no outcome data."""
import argparse,hashlib,json,math,time,os
from pathlib import Path
from datetime import datetime,timedelta,timezone
import numpy as np
from king_hl_micro_source import load_hours

def asof(a,b,p,t):
    end=int(t*1e6);lo=np.searchsorted(b,end-30_000_000,side='left');hi=np.searchsorted(b,end,side='left')
    valid=np.flatnonzero((a[lo:hi]*1000<end)&(a[lo:hi]*1000>=end-30_000_000))
    if len(valid)==0:return None
    event=a[lo:hi][valid];j=valid[np.flatnonzero(event==event.max())[-1]]
    return float(p[lo+j])

def inputs(blocks,day):
    import pandas as pd
    if not blocks:return pd.DataFrame(),{}
    arrays=[blocks[k] for k in sorted(blocks)]
    a,b,p=[np.concatenate([x[i] for x in arrays]) for i in range(3)]
    order=np.argsort(b,kind='stable');a,b,p=[x[order] for x in (a,b,p)]
    rows=[];closes={}
    for j in range(96):
        close=day.timestamp()+900*j;end=close-270
        times=[end-15*(127-i) for i in range(128)]
        vals=[asof(a,b,p,t) for t in times]
        if any(x is None or x<=0 for x in vals):continue
        values=np.log(np.asarray(vals)/vals[-1])*10000
        if not np.isfinite(values).all():raise ValueError('Invalid price input')
        tag=str(int(close));closes[tag]=close
        rows.extend(dict(id=tag,timestamp=pd.Timestamp(t,unit='s'),value=float(y)) for t,y in zip(times,values))
    return pd.DataFrame(rows),closes

def run(day,manifest,sha,model,model_sha,out):
    os.environ["HF_HUB_OFFLINE"]="1"
    os.environ["TRANSFORMERS_OFFLINE"]="1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
    import pandas as pd
    import torch
    from chronos import Chronos3Pipeline
    md=model/'model_manifest.json'
    if hashlib.sha256(md.read_bytes()).hexdigest()!=model_sha:raise ValueError('Model manifest mismatch')
    m=json.loads(md.read_text())
    if m['model_id']!='amazon/chronos-3-synth-tiny' or m['revision']!='93409134b8e43dc29d3c3db93f762eba2dc19b56' or m['license']!='apache-2.0':raise ValueError('Untrusted model identity')
    for k,v in m['files'].items():
        f=model/k
        if f.stat().st_size!=v['bytes'] or hashlib.sha256(f.read_bytes()).hexdigest()!=v['sha256']:raise ValueError('Model file mismatch')
    hours=[day+timedelta(hours=i-1) for i in range(25)]
    blocks,n=load_hours(manifest,sha,hours);df,closes=inputs(blocks,day)
    if not closes:raise ValueError('No complete causal sequences')
    torch.set_num_threads(2)
    start=time.monotonic()
    modelp=Chronos3Pipeline.from_pretrained(str(model.resolve()),device_map='cpu',local_files_only=True,trust_remote_code=False)
    forecast=modelp.predict_df(df,prediction_length=18,quantile_levels=[0.1,0.5,0.9],id_column='id',timestamp_column='timestamp',target='value',cross_learning=False,batch_size=32,context_length=128)
    forecast['id']=forecast['id'].astype(str)
    # Cross-learning defaults to True in Chronos 3. Disable it so later windows cannot leak into earlier windows.
    first=next(iter(closes));single=modelp.predict_df(df[df['id']==first],prediction_length=18,quantile_levels=[0.1,0.5,0.9],id_column='id',timestamp_column='timestamp',target='value',cross_learning=False,batch_size=1,context_length=128)
    group=forecast[forecast['id']==first].sort_values('timestamp');single=single.sort_values('timestamp')
    parity=float(np.max(np.abs(group[['0.1','0.5','0.9']].to_numpy()-single[['0.1','0.5','0.9']].to_numpy())))
    if parity>1e-3:raise ValueError('Cross-window forecast parity failure')
    rows={}
    if forecast['id'].nunique()!=len(closes):raise ValueError('Forecast ID mismatch')
    for k,group in forecast.groupby('id'):
        close=closes[k];group=group.sort_values('timestamp')
        if len(group)!=18 or pd.to_datetime(group.iloc[-1]['timestamp'],utc=True).timestamp()!=close:raise ValueError('Output horizon mismatch')
        row=group.iloc[-1];q=[float(row[str(x)]) for x in (.1,.5,.9)]
        if not all(math.isfinite(x) for x in q) or not q[0]<=q[1]<=q[2]:continue
        rows[str(close)]=q
    result=dict(day=day.date().isoformat(),model_revision=m['revision'],model_manifest_sha=model_sha,source_manifest_sha=sha,source_clock='block_time proxy not receipt',checkpoint_seconds=240,cutoff_lag_seconds=17,input_end_seconds_to_close=270,context=128,interval_seconds=15,prediction_length=18,quantiles=[.1,.5,.9],cross_learning=False,independent_parity_max_bp=parity,source_hours=len(blocks),source_trades=n,input_windows=len(closes),valid_forecasts=len(rows),elapsed_seconds=time.monotonic()-start,features=rows)
    with out.open('x') as f:json.dump(result,f,allow_nan=False,separators=(',',':'))
    print(result['day'],result['input_windows'],result['valid_forecasts'],result['elapsed_seconds'],hashlib.sha256(out.read_bytes()).hexdigest())

def main():
    p=argparse.ArgumentParser()
    for k in ('manifest','model','output'):p.add_argument('--'+k,type=Path,required=True)
    for k in ('day','manifest-sha256','model-sha256'):p.add_argument('--'+k,required=True)
    a=p.parse_args();day=datetime.fromisoformat(a.day).replace(tzinfo=timezone.utc)
    if not datetime(2026,7,1,tzinfo=timezone.utc)<=day<=datetime(2026,7,20,tzinfo=timezone.utc) or day.hour or day.minute or day.second or day.microsecond:raise ValueError('Unexpected historical date')
    out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError("New private report required")
    run(day,a.manifest,a.manifest_sha256,a.model,a.model_sha256,out)
if __name__=='__main__':main()
