"""M111: fixed daily independent trade-flow feature recipe, August 480s historical stress."""
import argparse,json,hashlib
from datetime import date,timedelta
from pathlib import Path
from king_micro_context import load_context,context_features
from king_pooled_joint import SPECS,stamp,make_row
from king_paired_walkforward import ts
from king_quote_calibration import checked
from king_debit_cap import FEE,resized,replay
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,quality,diagnostic
from king_debit_attribution import tape,metrics
from king_daily_micro_context import qualified_day
AUG_DAYS=[(date(2026,7,31)+timedelta(days=i)).isoformat() for i in range(23)]
AUG=next(s for s in SPECS if s[-1]=='aug1_22')

def eligible_single(r,t):return r['close']<t and r['receipt']<t-1800

def count_days(rows):return len({int(r['close']//86400) for r in rows})

def load(root,manifest,sha,identity,identity_sha):
    ix,files=load_context(manifest,sha,identity,identity_sha,expected_days=AUG_DAYS)
    name,source_sha,lo,hi,count,part=AUG
    d=checked(root/('KalshiEdge_BTC480_'+name+'.json'),source_sha)
    raw=[x for v in d['days'].values() for x in v['data']] if 'days' in d else d['data']
    if len(raw)!=count:raise ValueError('Unexpected August archive count')
    seen=set();closes=set();ev={};orig=[];matched=[];features={}
    for item in raw:
        ticker=item['row']['ticker'];e=item['evidence'] if 'evidence' in item else d['evidence'][ticker]
        r=make_row(item,e,stamp(lo),stamp(hi))
        if ticker in seen or r['close'] in closes:raise ValueError('Duplicate August market')
        seen.add(ticker);closes.add(r['close'])
        if not r['options']:continue
        orig.append(r);ev[r['close']]=e
        f=context_features(ix,r['at'])
        if f is not None:matched.append(r);features[r['close']]=f
    return sorted(ix),sorted(orig,key=lambda r:r['close']),ev,sorted(matched,key=lambda r:r['close']),features

def run(root,manifest,sha,identity,identity_sha,fp):
    included,orig,ev,matched,features=load(root,manifest,sha,identity,identity_sha)
    out=dict(scope='Fixed daily earlier-only independent inferred-source microstructure recipe on August 480s historical support proxies; different horizon/calendar, not pristine or actual fills.',source_sha=sha,identity_sha=identity_sha,normalized_sha=AUG[1],included_days=included,excluded_days=[d for d in AUG_DAYS if d not in included],original=len(orig),matched=len(matched),daily_coverage={},results={},quality={},diagnostic={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    fdata=dict(source_sha=sha,identity_sha=identity_sha,normalized_sha=AUG[1],cutoff_lag_seconds=17,features=features)
    with fp.open('x') as f:json.dump(fdata,f,allow_nan=False,separators=(',',':'))
    out['features_sha']=hashlib.sha256(fp.read_bytes()).hexdigest()
    for kind in FEE:
        def extend(p):
            a=resized(p,ev[p['close']],kind)
            a['options']=[dict(o,x=o['x']+[z*(1 if o['side']=='yes' else -1) for z in features[a['close']]]) for o in a['options']]
            return a
        pred={k:[] for k in ('base','external')};qualified=0
        for day in range(8,23):
            lo=f'2026-08-{day:02d}';t=ts(lo);training=[p for p in matched if eligible_single(p,t)];target=[p for p in matched if t<=p['close']<t+86400]
            ok=qualified_day(len(training),count_days(training),len(target))
            out['daily_coverage'][lo]=dict(train=len(training),train_days=count_days(training),target=len(target),qualified=ok)
            if not ok:continue
            qualified+=1
            tr=[r for p in training if (r:=extend(p))['options']];ta=[extend(p) for p in target]
            for tag,n in (('base',8),('external',14)):pred[tag].extend(probabilities(ta,fit(tr,n)))
        if qualified<7 or len(pred['base'])<500:
            out['results'][kind]=dict(qualification='INSUFFICIENT_MATCHED_COVERAGE',days=qualified,markets=len(pred['base']));continue
        out['results'][kind]={}
        for k,r in pred.items():
            a=replay(r);m=metrics(tape(r))
            if any(round(m[q],5)!=a[q] for q in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
            out['results'][kind][k]=dict(replay=a,concentration=m,leave_one_day_out=[min(a['pnl']-v for v in a['daily_net'].values()),max(a['pnl']-v for v in a['daily_net'].values())])
        out['quality'][kind]={k:quality(r) for k,r in pred.items()};out['diagnostic'][kind]={k:diagnostic(r) for k,r in pred.items()};out['paired'][kind]=paired(pred['base'],pred['external'])
        print(kind,{k:{q:r['replay'][q] for q in ('intents','supported','wins','pnl','spent','drawdown')} for k,r in out['results'][kind].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','manifest','identity','features','output'):p.add_argument('--'+k,required=True,type=Path)
    for k in ('manifest-sha256','identity-sha256'):p.add_argument('--'+k,required=True)
    a=p.parse_args();fp=a.features.resolve();out=a.output.resolve();repo=Path(__file__).resolve().parent
    if fp==out or any(x.exists() or x.is_relative_to(repo) for x in (fp,out)):raise ValueError('New private external paths required')
    r=run(a.archive_root,a.manifest,a.manifest_sha256,a.identity,a.identity_sha256,fp)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
