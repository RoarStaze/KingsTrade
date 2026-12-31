"""M142: frozen earlier book + flow model on locally retained historical sources only."""
import argparse,json,math,hashlib
from datetime import datetime,timedelta,timezone
from pathlib import Path
from king_depth_context import EARLIER_BLOCKS,expected_hours,stamp,parse_snapshot,book_index
from king_fresh_depth import fresh_book_feature
from king_explicit_micro_compare import validate_vector
from king_aug_explicit_compare import load_august,validate_lighter,LIGHTER_FEATURE_SHA
from king_frozen_micro_context import load_block,TARGETS
from king_reverse_replication import INPUT_SHA
from king_paired_walkforward import ts
from king_aug_micro_context import eligible_single,count_days
from king_debit_cap import FEE,resized
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities
from king_reverse_factorization import summarize
from king_quote_calibration import checked

M86_SHA='1dd12414a2059b9fbe20b8026faeae59596567cf767de7b702d6da26cb0e5452'
M132_SHA='dbb48dce11e0dc8969e3a284ebbd95c49f7c60288842636d68f936edd2be20f7'
NAMES=('base','book','flow','combined')

def validate_book(v):
    if not isinstance(v,list) or len(v)!=4 or any(type(x) not in (int,float) or not math.isfinite(x) for x in v) or any(abs(x)>1 for x in v[:3]) or abs(v[3])>2:
        raise ValueError('Invalid book feature vector')
    return v

def append_source(r,book,flow):
    z=(validate_book(book) if book is not None else [])+(validate_vector(flow) if flow is not None else [])
    if any(o['side'] not in ('yes','no') or len(o['x'])!=8 for o in r['options']):raise ValueError('Invalid common features')
    return dict(r,options=[dict(o,x=o['x']+[v*(1 if o['side']=='yes' else -1) for v in z]) for o in r['options']])

def target_days():return [f'2026-09-{i}' for i in range(25,31)]

def features(manifest,out):
    # Local-only derivation; import LZ4 only when the authorized raw archive is needed.
    import lz4.frame
    m=checked(manifest,M86_SHA)
    if m['source']!='https://registry.opendata.aws/aws-public-blockchain/' or m['blocks']!=[list(x) for x in EARLIER_BLOCKS] or [x['hour'] for x in m['results']]!=expected_hours(EARLIER_BLOCKS):
        raise ValueError('Unexpected M86 source archive')
    start=stamp('2026-09-25')-timedelta(hours=1);end=stamp('2026-10-01')
    rows=[];hours=0;invalid=0
    for r in m['results']:
        h=stamp(r['hour'])
        if not start<=h<end or 'error' in r:continue
        name=h.strftime('%Y%m%d-%H')+'.lz4'
        if name!=r['file']:raise ValueError('Unexpected raw object identity')
        raw=(manifest.parent/name).read_bytes()
        if len(raw)!=r['bytes'] or hashlib.sha256(raw).hexdigest()!=r['sha256']:raise ValueError('Raw digest mismatch')
        hours+=1;seen=set()
        for line in lz4.frame.decompress(raw).splitlines():
            try:rows.append(parse_snapshot(json.loads(line),h,seen))
            except (ValueError,TypeError,KeyError,IndexError,OverflowError):invalid+=1
    ix=book_index(rows);grid={};coverage={}
    for d in target_days():
        t=ts(d);n=0
        for j in range(96):
            c=t+900*j;f=fresh_book_feature(ix,c-480)
            if f is not None:grid[c]=validate_book(f);n+=1
        coverage[d]=n
    report=dict(scope='Local verified historical public aggregate source, no labels',source_sha=M86_SHA,
        expected_hours=145,hours=hours,snapshots=len(rows),invalid=invalid,checkpoint_seconds=480,lag_seconds=17,max_age=30,coverage=coverage,features=grid)
    with out.open('x') as f:json.dump(report,f,allow_nan=False,indent=2)
    return report

def validate_grid(d,days):
    out={};clocks={ts(day)+900*j for day in days for j in range(96)}
    for k,v in d.items():
        c=float(k)
        if c not in clocks or c in out:raise ValueError('Invalid book grid clock')
        out[c]=validate_book(v)
    return out

def run(root,aug_book,aug_lighter,target_book,target_sha,inputs):
    ab=checked(aug_book,M132_SHA)
    if ab['checkpoint_seconds']!=480 or ab['cutoff_seconds']!=17 or ab['max_age_seconds']!=30 or ab['completed_hours']!=170:
        raise ValueError('Unexpected M132 partial feature identity')
    aug_grid=validate_grid(ab['features'],[f'2026-08-{i:02d}' for i in range(1,23)])
    aug_flow=validate_lighter(checked(aug_lighter,LIGHTER_FEATURE_SHA));orig,ev=load_august(root)
    cutoff=ts('2026-08-08')
    train=[r for r in orig if r['close'] in aug_grid and r['close'] in aug_flow and eligible_single(r,cutoff)]
    book=checked(target_book,target_sha)
    if book['source_sha']!=M86_SHA or book['expected_hours']!=145 or book['checkpoint_seconds']!=480 or book['lag_seconds']!=17 or book['max_age']!=30 or list(book['coverage'])!=target_days():
        raise ValueError('Unexpected M86 target feature identity')
    sep_grid=validate_grid(book['features'],target_days())
    for day,n in book['coverage'].items():
        if n!=sum(ts(day)<=t<ts(day)+86400 for t in sep_grid):raise ValueError('Feature coverage mismatch')
    d=checked(inputs,INPUT_SHA);v=d['sep']
    args=(inputs.parent/v['manifest'],v['manifest_sha'],inputs.parent/v['identity'],v['identity_sha'])
    _,_,te,orig,sep_flow=load_block(root,*args,TARGETS['sep'])
    target=[r for r in orig if ts('2026-09-25')<=r['close']<ts('2026-10-01') and r['close'] in sep_grid and r['close'] in sep_flow]
    if {r['close'] for r in train}&{r['close'] for r in target}:raise ValueError('Overlapping train and target')
    out=dict(scope='Separate frozen local-source historical support proxy experiment; no independent holdout or actual fills.',
        train_cutoff='2026-08-08T00:00:00Z',train=len(train),train_days=count_days(train),target=len(target),target_days=count_days(target),
        source=dict(august=M132_SHA,september=target_sha,raw_manifest=M86_SHA,lighter=INPUT_SHA),results={},no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    if len(train)<500 or count_days(train)<7 or len(target)<500 or count_days(target)<5:
        return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    for fee in FEE:
        pred={}
        for k,n in zip(NAMES,(8,12,14,18)):
            def extend(p,e,b,f):
                r=resized(p,e[p['close']],fee);c=p['close']
                return append_source(r,b[c] if k in ('book','combined') else None,f[c] if k in ('flow','combined') else None)
            tr=[r for p in train if (r:=extend(p,ev,aug_grid,aug_flow))['options']]
            ta=[extend(p,te,sep_grid,sep_flow) for p in target]
            pred[k]=probabilities(ta,fit(tr,n))
        out['results'][fee]=dict(results={k:summarize(r) for k,r in pred.items()},paired={
            base+'_'+k:paired(pred[base],pred[k]) for base,k in (('base','book'),('base','flow'),('base','combined'),('book','combined'),('flow','combined'))})
        print(fee,{k:{q:v['replay'][q] for q in ('supported','wins','pnl','drawdown')} for k,v in out['results'][fee]['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='task',required=True)
    a=sub.add_parser('features');a.add_argument('--manifest',required=True,type=Path);a.add_argument('--output',required=True,type=Path)
    a=sub.add_parser('evaluate')
    for n in ('archive-root','aug-book','aug-lighter','target-book','inputs','output'):a.add_argument('--'+n,required=True,type=Path)
    a.add_argument('--target-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external output required')
    if a.task=='features':
        r=features(a.manifest,out);print('source',r['hours'],r['snapshots'],r['invalid'],len(r['features']),hashlib.sha256(out.read_bytes()).hexdigest(),flush=True)
    else:
        r=run(a.archive_root,a.aug_book,a.aug_lighter,a.target_book,a.target_sha256,a.inputs)
        with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
