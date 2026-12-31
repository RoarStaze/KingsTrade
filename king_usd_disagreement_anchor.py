"""M177: fixed market-probit residual USD anchor on stored print support."""
import argparse,json,math
from pathlib import Path
from scipy.special import ndtri,expit
from king_usd_supported_anchor import source_map,BLOCKS
from king_monotone_price import load,sigmoid
from king_reverse_factorization import market_example,market_inputs,fit_reverse,decode,summarize
from king_debit_cap import FEE,resized,replay
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_market_intercept import fit_intercept
from king_joint_depth import predict_binary
from king_common_dynamics import paired
from king_source_direction import scores
from king_coinflip_diagnostic import paired_bootstrap
from king_quote_calibration import checked
PRIOR_SHA='3dfdb92a829622685f577c008609954b0536a0b79ceaee7f61e4491ec9e660ca'
NAMES=('raw','intercept','usd_anchor','usdt_residual','usd_residual')

def residual(logit,gap):
    p=sigmoid(logit)
    if not math.isfinite(gap) or not -8<=gap<=8:raise ValueError('Invalid standardized gap')
    return gap-float(ndtri(max(1e-6,min(1-1e-6,p))))

def features(x,g,u,k):
    p=x[0]
    if k=='usd_anchor':return [p,u]
    if k=='usdt_residual':return [p,residual(p,g)]
    if k=='usd_residual':return [p,residual(p,u)]
    raise ValueError('Unknown fixed anchor')

def predict(rows,src,b0,mods,w,l):
    pred={k:[] for k in NAMES};fc=[]
    for r in rows:
        x=market_inputs(r,8);opts={k:[] for k in pred}
        if x is not None:
            p=dict(raw=sigmoid(x[0]),intercept=float(expit(x[0]+b0)));g,u=src[r['close']]
            p.update({k:anchor_predict(features(x,g,u,k),m) for k,m in mods.items()})
            fc.append(dict(close=r['close'],yes=market_example(r,8)[1],**p))
            st=[(o,predict_binary(w,o['x'][:8]),predict_binary(l,o['x'][:8])) for o in r['options']]
            for k,q in p.items():
                for o,sw,sl in st:
                    z=q if o['side']=='yes' else 1-q;s,b=decode(z,sw,sl);opts[k].append(dict(o,s=s,p=b))
        for k in NAMES:pred[k].append(dict(r,options=opts[k]))
    return pred,fc

def describe(pred,fc):
    y=[r['yes'] for r in fc];d=[r['close']//86400 for r in fc];b=[r['intercept'] for r in fc]
    return dict(results={k:summarize(v) for k,v in pred.items()},
                accuracy={k:scores(y,[r[k] for r in fc]) for k in NAMES},
                paired_forecast={k:paired_bootstrap(y,[r[k] for r in fc],b,d) for k in NAMES if k!='intercept'},
                paired_value={k:paired(pred['intercept'],v) for k,v in pred.items() if k!='intercept'})

def exact(pred,fc,ref):
    y=[r['yes'] for r in fc]
    for k in ('raw','intercept','usd_anchor'):
        if json.loads(json.dumps(replay(pred[k])))!=ref['results'][k]['replay'] or scores(y,[r[k] for r in fc])!=ref['accuracy'][k]:raise ValueError('M175 fixed comparator mismatch')

def run(root,prior):
    rows,ev,_=load(root);src,sc=source_map(root)
    eligible=[r for r in rows if r['close'] in src]
    if sc!=prior['source_archive'] or len(eligible)!=prior['matched']:raise ValueError('M175 source coverage mismatch')
    out=dict(scope='Historical USD source-minus-market-probit residual research, not actual fills, independent outcome evidence or promotion.',prior_sha=PRIOR_SHA,blocks={},continuous={},authorizes_orders=False,authorizes_promotion=False,no_trade=dict(trades=0,pnl=0.))
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in eligible];allpred={k:[] for k in NAMES};fc=[]
        for lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b];ref=prior['blocks'][lo][fee]
            if (len(tr),len(ta),sum(bool(p['options']) for p in ta))!=(ref['train'],ref['target'],ref['feasible']):raise ValueError('M175 cohort mismatch')
            if 'qualification' in ref:continue
            xy=[market_example(r,8) for r in tr];x=[z for z,_ in xy];y=[v for _,v in xy];b0=fit_intercept([z[0] for z in x],y);s=fit_reverse(tr,8)
            mods={k:fit_anchor([features(z,*src[p['close']],k) for p,z in zip(tr,x)],y) for k in ('usd_anchor','usdt_residual','usd_residual')}
            if s is None or any(v is None for v in mods.values()):raise ValueError('M175 earlier fit mismatch')
            _,_,w,l=s;pred,f=predict(ta,src,b0,mods,w,l);exact(pred,f,ref);res=describe(pred,f);out['blocks'].setdefault(lo,{})[fee]=res
            for k in NAMES:allpred[k].extend(pred[k])
            fc.extend(f)
            print(lo,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],res['accuracy'][k]['accuracy']) for k,v in res['results'].items()},flush=True)
        if fc:
            exact(allpred,fc,prior['continuous'][fee]);out['continuous'][fee]=describe(allpred,fc)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
