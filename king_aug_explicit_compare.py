"""M125/M126: fixed independent-source August 480s historical research; no live operations."""
import argparse,json
from pathlib import Path
from king_aug_micro_context import AUG,eligible_single,count_days
from king_pooled_joint import stamp,make_row
from king_paired_walkforward import ts,eligible,days
from king_quote_calibration import checked
from king_explicit_micro_compare import (load_explicit,times,validate_vector,load_lighter as load_july_lighter,
                                         load_markets as load_july_markets,extend as extend_july)
from king_debit_cap import FEE,resized,replay
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,quality,diagnostic
from king_debit_attribution import tape,metrics
from king_daily_micro_context import qualified_day

LIGHTER_SOURCE_SHA='23ef48b483f435cdc12dd94d76b297e9512e48d9f4fd07d6e06449906a01af48'
LIGHTER_IDENTITY_SHA='d615791829a5f75d519e161a575af646d9fea4ca77d803d03b89fd6f94c5e04a'
LIGHTER_FEATURE_SHA='12c5a87afd715aca52dfa025aecf2350fe44176082cb3e3fa760772702c4d84f'
JULY_EXPLICIT_SHA='d4a90791612113b543fd41765df58529f249f0db1adedc4b8ed64ff0404c3bdc'
NAMES=('base','lighter','explicit')
PAIRS=(('base','lighter'),('base','explicit'),('lighter','explicit'))

def august_calendar():return [f'2026-08-{day:02d}' for day in range(1,23)]

def validate_lighter(d):
    if d['source_sha']!=LIGHTER_SOURCE_SHA or d['identity_sha']!=LIGHTER_IDENTITY_SHA or d['normalized_sha']!=AUG[1] or d['cutoff_lag_seconds']!=17:
        raise ValueError('Unexpected August Lighter identity')
    expected=set().union(*(times(day) for day in august_calendar()))
    out={}
    for k,v in d['features'].items():
        t=float(k)
        if t not in expected or t in out:raise ValueError('Unexpected or duplicate August Lighter close')
        out[t]=validate_vector(v)
    return out

def load_august(root):
    name,sha,lo,hi,count,_=AUG
    data=checked(root/('KalshiEdge_BTC480_'+name+'.json'),sha)
    raw=[x for v in data['days'].values() for x in v['data']] if 'days' in data else data['data']
    if len(raw)!=count:raise ValueError('Unexpected market count')
    seen=set();closes=set();ev={};rows=[]
    for item in raw:
        ticker=item['row']['ticker'];e=item['evidence'] if 'evidence' in item else data['evidence'][ticker]
        r=make_row(item,e,stamp(lo),stamp(hi))
        if ticker in seen or r['close'] in closes:raise ValueError('Duplicate August market')
        seen.add(ticker);closes.add(r['close'])
        if r['options']:rows.append(r);ev[r['close']]=e
    return sorted(rows,key=lambda r:r['close']),ev

def training_before(rows,at):
    return [r for r in rows if eligible_single(r,at)]

def append_features(r,features):
    values=validate_vector(features)
    if any(o['side'] not in ('yes','no') for o in r['options']):raise ValueError('Unexpected candidate side')
    return dict(r,options=[dict(o,x=o['x']+[z*(1 if o['side']=='yes' else -1) for z in values]) for o in r['options']])

def extend_august(p,ev,feat,kind):
    r=resized(p,ev[p['close']],kind)
    return r if feat is None else append_features(r,feat[r['close']])

def compare(pred):
    result={}
    for key,r in pred.items():
        a=replay(r);m=metrics(tape(r))
        if any(round(m[q],5)!=a[q] for q in ('intents','supported','wins','pnl','spent','expected')):
            raise ValueError('Tape mismatch')
        result[key]=dict(replay=a,concentration=m,leave_one_day_out=[
            min(a['pnl']-v for v in a['daily_net'].values()),max(a['pnl']-v for v in a['daily_net'].values())])
    return dict(results=result,quality={k:quality(r) for k,r in pred.items()},
                diagnostic={k:diagnostic(r) for k,r in pred.items()},paired={a+'_'+b:paired(pred[a],pred[b]) for a,b in PAIRS})

def run(root,manifest,sha,aug_lighter,july_manifest,july_lighter):
    explicit,coverage=load_explicit(manifest,sha,expected_calendar=august_calendar(),checkpoint_seconds=480)
    light=validate_lighter(checked(aug_lighter,LIGHTER_FEATURE_SHA))
    orig,ev=load_august(root)
    matched=[r for r in orig if r['close'] in light and r['close'] in explicit]
    features={'base':None,'lighter':light,'explicit':explicit}
    aug_cut=ts('2026-08-01')
    j_explicit,j_coverage=load_explicit(july_manifest,JULY_EXPLICIT_SHA)
    j_light=load_july_lighter(july_lighter);j_orig,j_ev=load_july_markets(root)
    j_match=[r for r in j_orig if r[1]['close'] in j_explicit and r[1]['close'] in j_light and eligible(r,aug_cut)]
    if any(r[1]['close']>=aug_cut for r in j_match) or {r[1]['close'] for r in j_match}&{r['close'] for r in matched}:
        raise ValueError('July/August overlap')
    j_features={'base':None,'lighter':j_light,'explicit':j_explicit}
    out=dict(scope='Fixed daily earlier-only explicit vs inferred BTC flow at August 480s, and frozen July 240s transfer. Reused historical support proxies; no pristine test, actual fills or live operations.',
             source_grid_manifest_sha=sha,lighter_feature_sha=LIGHTER_FEATURE_SHA,normalized_sha=AUG[1],source_coverage=coverage,
             original=len(orig),explicit_coverage=sum(r['close'] in explicit for r in orig),lighter_coverage=sum(r['close'] in light for r in orig),
             matched=len(matched),matched_days=count_days(matched),daily_coverage={},daily={},
             frozen=dict(july_source_sha=JULY_EXPLICIT_SHA,july_original=len(j_orig),july_training=len(j_match),july_days=days(j_match),source_coverage=j_coverage,results={}),
             no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    folds=[]
    for day in august_calendar()[7:]:
        cut=ts(day);train=training_before(matched,cut);target=[r for r in matched if cut<=r['close']<cut+86400]
        ok=qualified_day(len(train),count_days(train),len(target))
        out['daily_coverage'][day]=dict(train=len(train),train_days=count_days(train),target=len(target),qualified=ok)
        if ok:folds.append((train,target))
    for kind in FEE:
        pred={k:[] for k in NAMES}
        for train,target in folds:
            for k in NAMES:
                n=8 if k=='base' else 14;feat=features[k]
                tr=[r for p in train if (r:=extend_august(p,ev,feat,kind))['options']]
                ta=[extend_august(p,ev,feat,kind) for p in target]
                pred[k].extend(probabilities(ta,fit(tr,n)))
        if len(folds)<7 or len(pred['base'])<500:
            out['daily'][kind]=dict(qualification='INSUFFICIENT_MATCHED_COVERAGE',days=len(folds),markets=len(pred['base']))
        else:
            out['daily'][kind]=compare(pred)
            print('daily',kind,{k:{q:v['replay'][q] for q in ('intents','supported','wins','pnl','spent','drawdown')} for k,v in out['daily'][kind]['results'].items()},flush=True)
        if len(j_match)<500 or days(j_match)<7 or len(matched)<500 or count_days(matched)<7:
            out['frozen']['results'][kind]=dict(qualification='INSUFFICIENT_MATCHED_COVERAGE')
            continue
        pred={}
        for k in NAMES:
            n=8 if k=='base' else 14
            tr=[r for p in j_match if (r:=extend_july(p,j_ev,j_features[k],kind))['options']]
            ta=[extend_august(p,ev,features[k],kind) for p in matched]
            pred[k]=probabilities(ta,fit(tr,n))
        out['frozen']['results'][kind]=compare(pred)
        print('frozen',kind,{k:{q:v['replay'][q] for q in ('intents','supported','wins','pnl','spent','drawdown')} for k,v in out['frozen']['results'][kind]['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','source-grid-manifest','august-lighter-features','july-source-grid-manifest','july-lighter-features','output'):
        p.add_argument('--'+k,required=True,type=Path)
    p.add_argument('--source-grid-manifest-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,a.source_grid_manifest,a.source_grid_manifest_sha256,a.august_lighter_features,a.july_source_grid_manifest,a.july_lighter_features)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
