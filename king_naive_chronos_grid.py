"""M121: local fixed zero-drift Gaussian random-walk comparison quantiles."""
import argparse,json,math
from pathlib import Path
from datetime import datetime,timedelta,timezone
import numpy as np
from king_hl_micro_source import load_hours
from king_local_chronos_grid import inputs

def random_walk_quantiles(values):
    v=np.asarray(values)
    if v.shape!=(128,) or not np.isfinite(v).all():raise ValueError('Unexpected causal context')
    width=1.2815515655446004*math.sqrt(18)*float(np.std(np.diff(v),ddof=1))
    if not math.isfinite(width):raise ValueError('Invalid random-walk width')
    return [-width,0.,width]

def run(day,manifest,sha):
    hours=[day+timedelta(hours=i-1) for i in range(25)];blocks,n=load_hours(manifest,sha,hours)
    df,closes=inputs(blocks,day);rows={}
    if not df.empty:
        for k,g in df.groupby('id'):
            rows[str(closes[k])]=random_walk_quantiles(g.sort_values('timestamp')['value'].to_numpy())
    return dict(day=day.date().isoformat(),source_manifest_sha=sha,source_clock='block_time proxy not receipt',context=128,interval_seconds=15,prediction_length=18,checkpoint_seconds=240,cutoff_lag_seconds=17,input_end_seconds_to_close=270,quantiles=[.1,.5,.9],model='zero-drift-gaussian-random-walk-v1',features=rows)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--day',required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--manifest-sha256',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    day=datetime.fromisoformat(a.day).replace(tzinfo=timezone.utc)
    if not datetime(2026,7,1,tzinfo=timezone.utc)<=day<=datetime(2026,7,20,tzinfo=timezone.utc) or day.hour or day.minute or day.second or day.microsecond:raise ValueError('Unexpected date')
    out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    d=run(day,a.manifest,a.manifest_sha256)
    with out.open('x') as f:json.dump(d,f,allow_nan=False,separators=(',',':'))
if __name__=='__main__':main()
