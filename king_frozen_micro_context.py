"""M112: frozen August 480s independent microstructure feature recipe calendar stress."""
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
from king_aug_micro_context import AUG,eligible_single,count_days,load as load_aug
TARGETS={'aug':next(s for s in SPECS if s[-1]=='aug23_30'),'sep':next(s for s in SPECS if s[-1]=='sept'),'nov':next(s for s in SPECS if s[-1]=='nov')}

def source_calendar(lo,hi):
    a=date.fromisoformat(lo)-timedelta(days=1);b=date.fromisoformat(hi)
    return [(a+timedelta(days=i)).isoformat() for i in range((b-a).days)]

def disjoint(a,b):
    if {r['close'] for r in a}&{r['close'] for r in b}:raise ValueError('Archive overlap')

def load_block(root,m,ms,i,ids,spec):
    name,sha,lo,hi,count,part=spec
    ix,files=load_context(m,ms,i,ids,expected_days=source_calendar(lo,hi))
    d=checked(root/('KalshiEdge_BTC480_'+name+'.json'),sha)
    raw=[x for v in d['days'].values() for x in v['data']] if 'days' in d else d['data']
    if len(raw)!=count:raise ValueError('Unexpected historical count')
    seen=set();closes=set();ev={};orig=[];matched=[];feat={}
    for item in raw:
        ticker=item['row']['ticker'];e=item['evidence'] if 'evidence' in item else d['evidence'][ticker]
        r=make_row(item,e,stamp(lo),stamp(hi))
        if ticker in seen or r['close'] in closes:raise ValueError('Duplicate historical market')
        seen.add(ticker);closes.add(r['close'])
        if not r['options']:continue
        orig.append(r);ev[r['close']]=e
        f=context_features(ix,r['at'])
        if f is not None:matched.append(r);feat[r['close']]=f
    return sorted(ix),sorted(orig,key=lambda r:r['close']),ev,sorted(matched,key=lambda r:r['close']),feat

def extend(p,ev,feat,kind):
    r=resized(p,ev[p['close']],kind)
    r['options']=[dict(o,x=o['x']+[v*(1 if o['side']=='yes' else -1) for v in feat[p['close']]]) for o in r['options']]
    return r

def run(root,inputs,fp):
    aug=inputs['train'];inc,orig,ev,matched,feat=load_aug(root,*aug)
    previous=[r for r in matched if eligible_single(r,ts('2026-08-23'))]
    out=dict(scope='Fixed August 480s frozen source recipe on three later historical archives; reused outcomes, no actual fills, orders or independent holdout.',train_coverage=dict(original=len(orig),matched=len(matched),eligible=len(previous),days=count_days(previous),source_days=inc),blocks={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    all_features=dict(train=feat)
    cov=out['train_coverage']
    if cov['eligible']<500 or cov['days']<7:raise ValueError('Insufficient fixed training cohort')
    models={}
    for kind in FEE:
        tr=[r for p in previous if (r:=extend(p,ev,feat,kind))['options']]
        models[kind]={k:fit(tr,n) for k,n in (('base',8),('external',14))}
    for tag,spec in TARGETS.items():
        m,ms,i,ids=inputs[tag];inc,orig,te,matched,tf=load_block(root,m,ms,i,ids,spec)
        disjoint(previous,matched)
        all_features[tag]=tf
        o=dict(source_sha=ms,identity_sha=ids,normalized_sha=spec[1],source_days=inc,original=len(orig),matched=len(matched),days=count_days(matched),results={},quality={},diagnostic={},paired={})
        out['blocks'][tag]=o
        if len(matched)<200 or count_days(matched)<4:
            o['qualification']='INSUFFICIENT_MATCHED_COVERAGE';continue
        for kind,mods in models.items():
            target=[extend(r,te,tf,kind) for r in matched]
            pred={k:probabilities(target,model) for k,model in mods.items()}
            o['results'][kind]={}
            for k,r in pred.items():
                a=replay(r);m=metrics(tape(r))
                if any(round(m[q],5)!=a[q] for q in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
                o['results'][kind][k]=dict(replay=a,concentration=m,leave_one_day_out=[min(a['pnl']-v for v in a['daily_net'].values()),max(a['pnl']-v for v in a['daily_net'].values())])
            o['quality'][kind]={k:quality(r) for k,r in pred.items()};o['diagnostic'][kind]={k:diagnostic(r) for k,r in pred.items()};o['paired'][kind]=paired(pred['base'],pred['external'])
            print(tag,kind,{k:{q:r['replay'][q] for q in ('intents','supported','wins','pnl','spent','drawdown')} for k,r in o['results'][kind].items()},flush=True)
    with fp.open('x') as f:json.dump(all_features,f,allow_nan=False,separators=(',',':'))
    out['features_sha']=hashlib.sha256(fp.read_bytes()).hexdigest()
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','input-manifest','features','output'):p.add_argument('--'+k,required=True,type=Path)
    p.add_argument('--input-manifest-sha256',required=True)
    a=p.parse_args();fp=a.features.resolve();out=a.output.resolve();repo=Path(__file__).resolve().parent
    if fp==out or any(x.exists() or x.is_relative_to(repo) for x in (fp,out)):raise ValueError('New private external paths required')
    d=checked(a.input_manifest,a.input_manifest_sha256)
    if set(d)!=set(['train',*TARGETS]):raise ValueError('Unexpected fixed block keys')
    args={k:(a.input_manifest.parent/v['manifest'],v['manifest_sha'],a.input_manifest.parent/v['identity'],v['identity_sha']) for k,v in d.items()}
    r=run(a.archive_root,args,fp)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
