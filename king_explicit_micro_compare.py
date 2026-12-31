"""M119: causal daily economic comparison of two independent BTC market data sources."""
import argparse,json,math
from datetime import datetime,timedelta,timezone
from pathlib import Path
from king_hl_micro_source import SOURCE,BASE,COLS
from king_daily_micro_context import qualified_day,MANIFEST_SHA as LIGHTER_SOURCE_SHA,IDENTITY_SHA as LIGHTER_IDENTITY_SHA
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_debit_cap import FEE,resized,replay
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,quality,diagnostic
from king_debit_attribution import tape,metrics

LIGHTER_FEATURE_SHA='f8076215016cb5b63cd543cc05807565bde40a4e2dde67578d300c488da7e3e7'

def calendar():return [f'2026-07-{i:02d}' for i in range(1,21)]

def times(day):
    t=ts(day)
    return {t+i*900 for i in range(96)}

def validate_vector(v):
    if not isinstance(v,list) or len(v)!=6 or any(type(x) not in (int,float) or not math.isfinite(x) for x in v) or any(abs(x)>1 for x in v[3:]):raise ValueError('Invalid source feature vector')
    return v

def validate_grid(d,day,sha,*,checkpoint_seconds=240):
    if d['day']!=day or d['source_manifest_sha']!=sha or d['source_clock']!='block_time proxy not receipt' or checkpoint_seconds not in (240,480) or d['checkpoint_seconds']!=checkpoint_seconds or d['cutoff_lag_seconds']!=17:raise ValueError('Unexpected feature source identity or clock')
    out={}
    for key,v in d['features'].items():
        t=float(key)
        if t not in times(day) or t in out:raise ValueError('Invalid or duplicate fixed close')
        out[t]=validate_vector(v)
    return out

def load_explicit(path,sha,*,expected_calendar=None,checkpoint_seconds=240):
    d=checked(path,sha)
    if [v['day'] for v in d['days']]!=(calendar() if expected_calendar is None else list(expected_calendar)):raise ValueError('Unexpected fixed source calendar')
    out={};coverage=[]
    for row in d['days']:
        day=row['day'];ms=row['manifest_sha'];rs=row['report_sha'];fs=row['features_sha']
        m=checked(path.parent/row['manifest'],ms);r=checked(path.parent/row['report'],rs);f=checked(path.parent/row['features'],fs)
        if m['source']!=SOURCE or m['projection']!=COLS or m['source_clock']!='block_time proxy, not receipt':raise ValueError('Unexpected source projection')
        start=datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
        hours=[start+timedelta(hours=i-1) for i in range(25)]
        if [v['hour'] for v in m['hours']]!=[h.strftime('%Y-%m-%d-%H') for h in hours]:raise ValueError('Missing source hour')
        valid=0;count=0
        for v,h in zip(m['hours'],hours):
            if 'error' in v:continue
            expected=f'{BASE}/date={h.date()}/node_fills_by_block-{h.hour:02d}.parquet'
            if v['object']!=expected or v['file']!=h.strftime('%Y-%m-%d-%H')+'.npz' or not v['etag'] or v['object_size']<=0 or not 0<v['valid']<=v['total'] or len(v['file_sha'])!=64 or len(v['projected_sha'])!=64:raise ValueError('Unverified source identity')
            valid+=v['valid'];count+=1
        grid=validate_grid(f,day,ms,checkpoint_seconds=checkpoint_seconds)
        clocks={datetime.fromisoformat(k).timestamp():v for k,v in r['coverage'].items()}
        if r['manifest_sha']!=ms or r['source_hours']!=count or r['valid_trades']!=valid or r['total']!=96 or set(clocks)!=times(day) or any(type(v) is not bool for v in clocks.values()) or {k for k,v in clocks.items() if v}!=set(grid) or r['matched']!=len(grid):raise ValueError('Feature readiness report mismatch')
        if set(out)&set(grid):raise ValueError('Duplicate source closes')
        out.update(grid);coverage.append(dict(day=day,hours=count,trades=valid,features=len(grid)))
    return out,coverage

def load_lighter(p):
    d=checked(p,LIGHTER_FEATURE_SHA)
    if d['source_sha']!=LIGHTER_SOURCE_SHA or d['identity_sha']!=LIGHTER_IDENTITY_SHA or d['source_normalized_sha']!=SOURCE_SHA or d['cutoff_lag_seconds']!=17:raise ValueError('Unexpected Lighter feature identity')
    out={}
    for key,v in d['features'].items():
        t=float(key)
        if t in out:raise ValueError('Duplicate Lighter close')
        out[t]=validate_vector(v)
    return out

def load_markets(root):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    return orig,ev

def extend(p,ev,features,kind):
    a=resized(p[1],ev[p[1]['close']],kind)
    if features is not None:
        a['options']=[dict(o,x=o['x']+[z*(1 if o['side']=='yes' else -1) for z in features[a['close']]]) for o in a['options']]
    return a

def run(root,manifest,manifest_sha,lighter):
    explicit,coverage=load_explicit(manifest,manifest_sha);light=load_lighter(lighter)
    orig,ev=load_markets(root);matched=[p for p in orig if p[1]['close'] in explicit and p[1]['close'] in light]
    out=dict(scope='Fixed causal daily earlier-only explicit Hyperliquid vs inferred Lighter independent trade-flow feature recipe; reused July historical support proxies, no actual fills, independent holdout, or orders.',source_grid_manifest_sha=manifest_sha,lighter_feature_sha=LIGHTER_FEATURE_SHA,source_coverage=coverage,original=len(orig),explicit_only_coverage=sum(p[1]['close'] in explicit for p in orig),lighter_coverage=sum(p[1]['close'] in light for p in orig),matched=len(matched),daily_coverage={},results={},quality={},diagnostic={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for kind in FEE:
        pred={k:[] for k in ('base','lighter','explicit')};qualified=0
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo);training=[p for p in matched if eligible(p,t)];target=[p for p in matched if t<=p[0]['close']<t+86400]
            ok=qualified_day(len(training),days(training),len(target));out['daily_coverage'][lo]=dict(train=len(training),train_days=days(training),target=len(target),qualified=ok)
            if not ok:continue
            qualified+=1
            for k,feats,n in (('base',None,8),('lighter',light,14),('explicit',explicit,14)):
                tr=[r for p in training if (r:=extend(p,ev,feats,kind))['options']];ta=[extend(p,ev,feats,kind) for p in target]
                pred[k].extend(probabilities(ta,fit(tr,n)))
        if qualified<7 or len(pred['base'])<500:
            out['results'][kind]=dict(qualification='INSUFFICIENT_MATCHED_COVERAGE',days=qualified,markets=len(pred['base']));continue
        out['results'][kind]={}
        for k,r in pred.items():
            a=replay(r);m=metrics(tape(r))
            if any(round(m[q],5)!=a[q] for q in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
            out['results'][kind][k]=dict(replay=a,concentration=m,leave_one_day_out=[min(a['pnl']-v for v in a['daily_net'].values()),max(a['pnl']-v for v in a['daily_net'].values())])
        out['quality'][kind]={k:quality(r) for k,r in pred.items()};out['diagnostic'][kind]={k:diagnostic(r) for k,r in pred.items()}
        out['paired'][kind]={k:paired(pred[a],pred[b]) for k,a,b in (('base_lighter','base','lighter'),('base_explicit','base','explicit'),('lighter_explicit','lighter','explicit'))}
        print(kind,{k:{q:r['replay'][q] for q in ('intents','supported','wins','pnl','spent','drawdown')} for k,r in out['results'][kind].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','source-grid-manifest','lighter-features','output'):p.add_argument('--'+k,required=True,type=Path)
    p.add_argument('--source-grid-manifest-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external output required')
    r=run(a.archive_root,a.source_grid_manifest,a.source_grid_manifest_sha256,a.lighter_features)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
