"""M109: matched daily earlier-only microstructure adaptation research."""
import argparse
from pathlib import Path
import json,hashlib
from king_micro_context import load_context,context_features
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_debit_cap import FEE,resized,replay
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,quality,diagnostic
from king_debit_attribution import tape,metrics

MANIFEST_SHA='d479da65ac338a28e6ace7357011f1e93c47a7958889797e7f2272aa9e8cdd19'
IDENTITY_SHA='50794ab9f21ed231cd489bcec0713d31716607e8a12d50e36778521481fab608'

def qualified_day(train,train_days,target):
    return train>=500 and train_days>=7 and target>0

def load(root,manifest,identity):
    ms=MANIFEST_SHA;ids=IDENTITY_SHA
    ix,files=load_context(manifest,ms,identity,ids)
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
    return ms,ids,sorted(ix),orig,ev,matched,features

def run(root,manifest,identity,fp):
    ms,ids,included,orig,ev,matched,features=load(root,manifest,identity)
    out=dict(scope='Fixed causal daily expanding independent inferred-source microstructure; reused July support proxy, no actual fills or independent holdout.',source_sha=ms,identity_sha=ids,days=included,total=len(orig),matched=len(matched),daily_coverage={},results={},quality={},diagnostic={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    fdata=dict(source_sha=ms,identity_sha=ids,source_normalized_sha=SOURCE_SHA,cutoff_lag_seconds=17,features=features)
    if not fp.exists():
        with fp.open('x') as f:json.dump(fdata,f,allow_nan=False,separators=(',',':'))
    else:
        if json.loads(json.dumps(fdata))!=json.loads(fp.read_text()):raise ValueError('Feature reproduction mismatch')
    out['features_sha']=hashlib.sha256(fp.read_bytes()).hexdigest()
    for kind in FEE:
        def extend(p):
            a=resized(p[1],ev[p[1]['close']],kind)
            a['options']=[dict(o,x=o['x']+[z*(1 if o['side']=='yes' else -1) for z in features[a['close']]]) for o in a['options']]
            return a
        pred={k:[] for k in ('base','external')}
        qualified=0
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo)
            training=[p for p in matched if eligible(p,t)];target=[p for p in matched if t<=p[0]['close']<t+86400]
            ok=qualified_day(len(training),days(training),len(target))
            out['daily_coverage'][lo]=dict(train=len(training),train_days=days(training),target=len(target),qualified=ok)
            if not ok:continue
            qualified+=1
            tr=[r for p in training if (r:=extend(p))['options']];ta=[extend(p) for p in target]
            for k,n in (('base',8),('external',14)):pred[k].extend(probabilities(ta,fit(tr,n)))
        if qualified<7 or len(pred['base'])<500:
            out['results'][kind]=dict(qualification='INSUFFICIENT_MATCHED_COVERAGE',days=qualified,markets=len(pred['base']));continue
        out['results'][kind]={}
        for k,r in pred.items():
            a=replay(r);m=metrics(tape(r))
            if any(round(m[q],5)!=a[q] for q in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
            out['results'][kind][k]=dict(replay=a,concentration=m,leave_one_day_out=[min(a['pnl']-v for v in a['daily_net'].values()),max(a['pnl']-v for v in a['daily_net'].values())])
        out['quality'][kind]={k:quality(r) for k,r in pred.items()}
        out['diagnostic'][kind]={k:diagnostic(r) for k,r in pred.items()}
        out['paired'][kind]=paired(pred['base'],pred['external'])
        print(kind,{k:{q:r['replay'][q] for q in ('intents','supported','wins','pnl','spent','drawdown')} for k,r in out['results'][kind].items()},flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','manifest','identity','features','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve();fp=a.features.resolve();repo=Path(__file__).resolve().parent
    if out==fp or any(x.exists() or x.is_relative_to(repo) for x in (out,fp)):
        raise ValueError('New private external output and feature paths required')
    r=run(a.archive_root,a.manifest,a.identity,fp)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)

if __name__=='__main__':main()
