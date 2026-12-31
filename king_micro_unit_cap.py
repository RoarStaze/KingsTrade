"""M114: fixed one-contract cap on daily microstructure value selection."""
import argparse,json
from pathlib import Path
from decimal import Decimal as D
from king_daily_micro_context import load,qualified_day
from king_paired_walkforward import eligible,days,ts
from king_debit_cap import FEE,size_for_price,resized,replay
from king_size_aware import debit
from king_corrected_size import screen
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,quality,diagnostic
from king_debit_attribution import tape,metrics
from king_quote_calibration import checked
M109_SHA='be58a23fd49c6a8f82672f481b3961dc485bd13f28ee98e86f49e66b2e7c800a'

def capped_size(price,kind):return min(D('1.00'),size_for_price(price,kind))

def capped(row,ev,kind):
    opts=[]
    for o in row['options']:
        q=capped_size(o['price'],kind)
        if not q:continue
        d=debit(o['price'],kind,q);c=float(d/q)
        if not 0<c<1:continue
        x=list(o['x']);x[5]=c
        opts.append(dict(o,x=x,cost=c,qty=float(q),debit=float(d),supported=screen(ev,o['side'],o['price'],q)))
    return dict(row,options=opts)

def run(root,manifest,identity,prior_report):
    ref=checked(prior_report,M109_SHA)
    ms,ids,included,orig,ev,matched,features=load(root,manifest,identity)
    out=dict(scope='Fixed one-contract ceiling under ten-cent all-inclusive debit, matched daily source models on reused July support proxies; no independent holdout, fills or orders.',source_sha=ms,identity_sha=ids,matched=len(matched),results={},quality={},diagnostic={},coverage={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for kind in FEE:
        pred={k:[] for k in ('base','external','base_cap','external_cap')}
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo);training=[p for p in matched if eligible(p,t)];target=[p for p in matched if t<=p[0]['close']<t+86400]
            ok=qualified_day(len(training),days(training),len(target));out['coverage'][lo]=dict(train=len(training),train_days=days(training),target=len(target),qualified=ok)
            if not ok:continue
            for method,suffix in ((resized,''),(capped,'_cap')):
                def extend(p):
                    a=method(p[1],ev[p[1]['close']],kind)
                    a['options']=[dict(o,x=o['x']+[z*(1 if o['side']=='yes' else -1) for z in features[a['close']]]) for o in a['options']]
                    return a
                tr=[r for p in training if (r:=extend(p))['options']];ta=[extend(p) for p in target]
                for k,n in (('base',8),('external',14)):pred[k+suffix].extend(probabilities(ta,fit(tr,n)))
        if out['coverage']!=ref['daily_coverage']:raise ValueError('M109 coverage mismatch')
        out['results'][kind]={}
        for k,r in pred.items():
            a=replay(r);m=metrics(tape(r))
            if any(round(m[q],5)!=a[q] for q in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
            if k in ('base','external') and json.loads(json.dumps(a))!=ref['results'][kind][k]['replay']:raise ValueError('M109 comparator mismatch')
            out['results'][kind][k]=dict(replay=a,concentration=m,leave_one_day_out=[min(a['pnl']-v for v in a['daily_net'].values()),max(a['pnl']-v for v in a['daily_net'].values())])
        out['quality'][kind]={k:quality(r) for k,r in pred.items()};out['diagnostic'][kind]={k:diagnostic(r) for k,r in pred.items()}
        print(kind,{k:{q:r['replay'][q] for q in ('intents','supported','wins','pnl','spent','drawdown')} for k,r in out['results'][kind].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','manifest','identity','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,a.manifest,a.identity,a.prior_report)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
