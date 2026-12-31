"""M120: frozen synthetic-pretrained local forecast features for economic value."""
import argparse,json,math
from pathlib import Path
from king_explicit_micro_compare import calendar,times,load_explicit,load_markets,extend
from king_daily_micro_context import qualified_day
from king_paired_walkforward import eligible,days,ts
from king_quote_calibration import checked
from king_debit_cap import FEE,replay
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,quality,diagnostic
from king_debit_attribution import tape,metrics

MODEL_REVISION='93409134b8e43dc29d3c3db93f762eba2dc19b56'
MODEL_MANIFEST_SHA='8838cd2ac81424873dc8d934cc768e623bc1796bb355bdcccb92c293527cb4cc'

def quantile_features(x,side):
    if side not in ('yes','no') or len(x)!=3 or any(type(v) not in (int,float) or not math.isfinite(v) for v in x) or not x[0]<=x[1]<=x[2]:raise ValueError('Invalid forecast quantiles')
    return [float(x[1])*(1 if side=='yes' else -1),float(x[2]-x[0])]

def load_forecasts(path,sha,source_manifest,source_sha):
    g=checked(source_manifest,source_sha);d=checked(path,sha)
    if [v['day'] for v in d['days']]!=calendar() or [v['day'] for v in g['days']]!=calendar():raise ValueError('Unexpected fixed date calendar')
    out={};coverage=[]
    for row,source in zip(d['days'],g['days']):
        day=row['day'];x=checked(path.parent/row['forecast'],row['forecast_sha'])
        identity=dict(day=day,model_revision=MODEL_REVISION,model_manifest_sha=MODEL_MANIFEST_SHA,source_manifest_sha=source['manifest_sha'],source_clock='block_time proxy not receipt',checkpoint_seconds=240,cutoff_lag_seconds=17,input_end_seconds_to_close=270,context=128,interval_seconds=15,prediction_length=18,quantiles=[.1,.5,.9],cross_learning=False)
        if any(x[k]!=v for k,v in identity.items()) or x['cross_learning'] is not False or not math.isfinite(x['independent_parity_max_bp']) or not 0<=x['independent_parity_max_bp']<=.001:raise ValueError('Unexpected model/clock/isolation contract')
        grid={}
        for k,q in x['features'].items():
            t=float(k)
            if t not in times(day) or t in grid:raise ValueError('Unexpected forecast timestamp')
            quantile_features(q,'yes');grid[t]=q
        if x['valid_forecasts']!=len(grid) or not len(grid)<=x['input_windows']<=96 or set(grid)&set(out):raise ValueError('Forecast coverage mismatch')
        out.update(grid);coverage.append(dict(day=day,input_windows=x['input_windows'],forecasts=len(grid),parity=x['independent_parity_max_bp']))
    return out,coverage

def run(root,source,source_sha,forecasts,forecasts_sha):
    explicit,source_cov=load_explicit(source,source_sha);q,forecast_cov=load_forecasts(forecasts,forecasts_sha,source,source_sha)
    orig,ev=load_markets(root);matched=[p for p in orig if p[1]['close'] in explicit and p[1]['close'] in q]
    out=dict(scope='Fixed local synthetic-only Chronos-3 forecast covariate from causal external price history, earlier-only daily value support comparison; reused July labels, no actual fills, orders or independent holdout.',model_revision=MODEL_REVISION,model_manifest_sha=MODEL_MANIFEST_SHA,source_grid_manifest_sha=source_sha,forecast_manifest_sha=forecasts_sha,original=len(orig),matched=len(matched),source_coverage=source_cov,forecast_coverage=forecast_cov,daily_coverage={},results={},quality={},diagnostic={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    def build(p,kind,k):
        r=extend(p,ev,None if k=='base' else explicit,kind)
        if k=='chronos':
            r['options']=[dict(o,x=o['x']+quantile_features(q[r['close']],o['side'])) for o in r['options']]
        return r
    for kind in FEE:
        pred={k:[] for k in ('base','explicit','chronos')};qualified=0
        for i in range(8,21):
            lo=f'2026-07-{i:02d}';t=ts(lo)
            training=[p for p in matched if eligible(p,t)];target=[p for p in matched if t<=p[0]['close']<t+86400]
            ok=qualified_day(len(training),days(training),len(target));out['daily_coverage'][lo]=dict(train=len(training),train_days=days(training),target=len(target),qualified=ok)
            if not ok:continue
            qualified+=1
            for k,n in (('base',8),('explicit',14),('chronos',16)):
                tr=[r for p in training if (r:=build(p,kind,k))['options']];ta=[build(p,kind,k) for p in target]
                pred[k].extend(probabilities(ta,fit(tr,n)))
        if qualified<7 or len(pred['base'])<500:
            out['results'][kind]=dict(qualification='INSUFFICIENT_MATCHED_COVERAGE',days=qualified,markets=len(pred['base']));continue
        out['results'][kind]={}
        for k,r in pred.items():
            a=replay(r);m=metrics(tape(r))
            if any(round(m[z],5)!=a[z] for z in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
            out['results'][kind][k]=dict(replay=a,concentration=m,leave_one_day_out=[min(a['pnl']-v for v in a['daily_net'].values()),max(a['pnl']-v for v in a['daily_net'].values())])
        out['quality'][kind]={k:quality(r) for k,r in pred.items()};out['diagnostic'][kind]={k:diagnostic(r) for k,r in pred.items()}
        out['paired'][kind]={k:paired(pred[a],pred[b]) for k,a,b in (('base_explicit','base','explicit'),('base_chronos','base','chronos'),('explicit_chronos','explicit','chronos'))}
        print(kind,{k:{z:r['replay'][z] for z in ('intents','supported','wins','pnl','spent','drawdown')} for k,r in out['results'][kind].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','source-grid-manifest','forecast-manifest','output'):p.add_argument('--'+k,required=True,type=Path)
    for k in ('source-grid-manifest-sha256','forecast-manifest-sha256'):p.add_argument('--'+k,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private report required')
    r=run(a.archive_root,a.source_grid_manifest,a.source_grid_manifest_sha256,a.forecast_manifest,a.forecast_manifest_sha256)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
