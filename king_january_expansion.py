"""M213: fixed Jan 2026 training expansion on unchanged M138 historical targets."""
import argparse,json
from pathlib import Path
from king_january_warmup import load_sources,earlier,target
from king_monotone_price import load,BLOCKS,sigmoid
from king_broad_reverse import predict_with_prior
from king_reverse_factorization import fit_reverse,summarize
from king_joint_depth import probabilities
from king_common_dynamics import fit
from king_debit_cap import FEE,resized,replay
from king_economic_weight import errors,paired_dollars
from king_quote_calibration import checked
from king_paired_walkforward import ts
from king_aug_micro_context import count_days

REFERENCE='c688e416866bef5376f76513b474351a3564adebbf3138b669b5b5a3664b65a3'
NAMES=('factorized','raw_reverse')

def combine(a,b):
    out=a+b
    if len({r['close'] for r in out})!=len(out):raise ValueError('Overlapping training markets')
    return sorted(out,key=lambda r:r['close'])

def predict(train,test):
    m=fit_reverse(train,8)
    if m is None:raise ValueError('Insufficient earlier support states')
    n,_,w,l=m
    return dict(factorized=probabilities(test,fit(train,8)),
                raw_reverse=predict_with_prior(test,n,w,l,lambda x:sigmoid(x[0])))

def exact(pred,ref):
    for k in NAMES:
        if json.loads(json.dumps(replay(pred[k])))!=ref[k]['replay']:raise ValueError('M138 exact replay mismatch: '+k)

def comparison(base,expanded):
    return dict(original={k:dict(summarize(v),dollar_errors=errors(v)) for k,v in base.items()},
                expanded={k:dict(summarize(v),dollar_errors=errors(v)) for k,v in expanded.items()},
                paired_dollar={k:paired_dollars(base[k],expanded[k]) for k in NAMES})

def run(root,jan,feb,ref):
    groups,source=load_sources(jan,feb)
    j,je=groups[0];rows,ev,cov=load(root)
    if cov!=ref['archive_coverage']:raise ValueError('M138 archive coverage mismatch')
    combine(j,rows)
    out=dict(scope='Previously examined historical Jan expansion, identical M138 evaluation calendars; hypothetical print-supported economics, not actual fills or independent holdout.',
             source=source,archive_coverage=cov,blocks={},continuous={},authorizes_orders=False,authorizes_promotion=False,no_trade=dict(pnl=0,trades=0))
    for fee in FEE:
        r=[resized(z,ev[z['close']],fee) for z in rows];jr=[resized(z,je[z['close']],fee) for z in j]
        normal={k:[] for k in NAMES};expanded={k:[] for k in NAMES}
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=earlier(r,a);ta=target(r,a,b);jt=earlier(jr,a)
            orig=ref['blocks'][tag][fee]
            if 'qualification' in orig:continue
            if len(tr)!=orig['train'] or len(ta)!=orig['target']:raise ValueError('M138 cohort mismatch')
            x=predict(tr,ta);exact(x,orig['results'])
            y=predict(combine(tr,jt),ta)
            out['blocks'].setdefault(tag,{})[fee]=dict(train=len(tr),added=len(jt),target=len(ta),**comparison(x,y))
            for k in NAMES:normal[k].extend(x[k]);expanded[k].extend(y[k])
            print(tag,fee,len(tr),len(jt),{k:(replay(x[k])['pnl'],replay(y[k])['pnl']) for k in NAMES},flush=True)
        exact(normal,ref['continuous'][fee]['results'])
        out['continuous'][fee]=comparison(normal,expanded)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','jan','feb','reference','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,a.jan,a.feb,checked(a.reference,REFERENCE))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
