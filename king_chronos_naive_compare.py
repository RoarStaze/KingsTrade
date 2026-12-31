"""M121: classical zero-drift forecast width ablation vs local foundation forecast."""
import argparse,json
from pathlib import Path
from king_explicit_micro_compare import calendar,times,load_explicit,load_markets,extend
from king_chronos_value_compare import quantile_features,load_forecasts
from king_daily_micro_context import qualified_day
from king_paired_walkforward import eligible,days,ts
from king_quote_calibration import checked
from king_debit_cap import FEE,replay
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,quality,diagnostic
from king_debit_attribution import tape,metrics

def validate_naive(q):
    quantile_features(q,'yes')
    if q[1]!=0 or q[0]!=-q[2]:raise ValueError('Unexpected zero-drift quantiles')
    return q

def load_naive(path,sha,source,source_sha):
    d=checked(path,sha);s=checked(source,source_sha)
    if [v['day'] for v in d['days']]!=calendar() or [v['day'] for v in s['days']]!=calendar():raise ValueError('Unexpected fixed calendar')
    out={}
    for row,p in zip(d['days'],s['days']):
        day=row['day'];x=checked(path.parent/row['forecast'],row['forecast_sha'])
        expected=dict(day=day,source_manifest_sha=p['manifest_sha'],source_clock='block_time proxy not receipt',context=128,interval_seconds=15,prediction_length=18,checkpoint_seconds=240,cutoff_lag_seconds=17,input_end_seconds_to_close=270,quantiles=[.1,.5,.9],model='zero-drift-gaussian-random-walk-v1')
        if any(x[k]!=v for k,v in expected.items()):raise ValueError('Unexpected random-walk identity')
        grid={}
        for a,b in x['features'].items():
            t=float(a)
            if t not in times(day) or t in grid:raise ValueError('Invalid naive forecast date')
            grid[t]=validate_naive(b)
        if set(grid)&set(out):raise ValueError('Duplicate date')
        out.update(grid)
    return out

def run(root,source,source_sha,chrono,chrono_sha,naive,naive_sha,prior,prior_sha):
    explicit,_=load_explicit(source,source_sha);cf,_=load_forecasts(chrono,chrono_sha,source,source_sha)
    nf=load_naive(naive,naive_sha,source,source_sha);old=checked(prior,prior_sha)
    if old['source_grid_manifest_sha']!=source_sha or old['forecast_manifest_sha']!=chrono_sha:raise ValueError('Unexpected M120 prior')
    orig,ev=load_markets(root);matched=[p for p in orig if p[1]['close'] in explicit and p[1]['close'] in cf]
    if any(p[1]['close'] not in nf for p in matched):raise ValueError('Missing naive ablation counterpart')
    if len(matched)!=old['matched']:raise ValueError('Prior matched market count differs')
    out=dict(scope='Fixed zero-drift random-walk width ablation of synthetic-pretrained local forecast, same chronological economic model and matched historical supports; no real fills, orders or independent holdout.',source_grid_manifest_sha=source_sha,chrono_manifest_sha=chrono_sha,naive_manifest_sha=naive_sha,prior_sha=prior_sha,matched=len(matched),daily_coverage={},results={},quality={},diagnostic={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    def build(p,kind,k):
        r=extend(p,ev,None if k=='base' else explicit,kind)
        if k in ('naive','chronos'):
            q=(nf if k=='naive' else cf)[r['close']]
            r['options']=[dict(o,x=o['x']+quantile_features(q,o['side'])) for o in r['options']]
        return r
    for kind in FEE:
        pred={k:[] for k in ('base','explicit','naive','chronos')};qualified=0
        for i in range(8,21):
            lo=f'2026-07-{i:02d}';t=ts(lo);train=[p for p in matched if eligible(p,t)];target=[p for p in matched if t<=p[0]['close']<t+86400]
            ok=qualified_day(len(train),days(train),len(target));out['daily_coverage'][lo]=dict(train=len(train),train_days=days(train),target=len(target),qualified=ok)
            if not ok:continue
            qualified+=1
            for k,n in (('base',8),('explicit',14),('naive',16),('chronos',16)):
                tr=[r for p in train if (r:=build(p,kind,k))['options']];ta=[build(p,kind,k) for p in target]
                pred[k].extend(probabilities(ta,fit(tr,n)))
        if out['daily_coverage']!=old['daily_coverage']:raise ValueError('Prior coverage changed')
        if qualified<7 or len(pred['base'])<500:
            out['results'][kind]=dict(qualification='INSUFFICIENT_MATCHED_COVERAGE',days=qualified,markets=len(pred['base']));continue
        out['results'][kind]={}
        for k,r in pred.items():
            a=replay(r);m=metrics(tape(r))
            if any(round(m[z],5)!=a[z] for z in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
            v=dict(replay=a,concentration=m,leave_one_day_out=[min(a['pnl']-x for x in a['daily_net'].values()),max(a['pnl']-x for x in a['daily_net'].values())])
            if k!='naive' and json.loads(json.dumps(v))!=old['results'][kind][k]:raise ValueError('Exact M120 comparator mismatch')
            out['results'][kind][k]=v
        out['quality'][kind]={k:quality(r) for k,r in pred.items()};out['diagnostic'][kind]={k:diagnostic(r) for k,r in pred.items()}
        out['paired'][kind]={k:paired(pred[a],pred[b]) for k,a,b in (('explicit_naive','explicit','naive'),('naive_chronos','naive','chronos'))}
        print(kind,{k:{z:r['replay'][z] for z in ('intents','supported','wins','pnl','spent','drawdown')} for k,r in out['results'][kind].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','source-grid-manifest','forecast-manifest','naive-manifest','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    for k in ('source-grid-manifest-sha256','forecast-manifest-sha256','naive-manifest-sha256','prior-report-sha256'):p.add_argument('--'+k,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private report required')
    r=run(a.archive_root,a.source_grid_manifest,a.source_grid_manifest_sha256,a.forecast_manifest,a.forecast_manifest_sha256,a.naive_manifest,a.naive_manifest_sha256,a.prior_report,a.prior_report_sha256)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
