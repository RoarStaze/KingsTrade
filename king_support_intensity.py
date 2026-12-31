"""M186: outcome-dependent acquisition support with causal print intensity."""
import argparse,json
from pathlib import Path
from king_vwap_displacement import load,M182_SHA
from king_own_flow_anchor import BLOCKS,values
from king_quote_calibration import checked
from king_reverse_factorization import market_inputs,fit_reverse,binary,decode,summarize
from king_debit_cap import FEE,resized,replay
from king_joint_depth import predict_binary
from king_monotone_price import sigmoid
from king_aug_micro_context import eligible_single
from king_paired_walkforward import ts
from king_common_dynamics import paired

M185_SHA='47aa0a4fd4626ae29db61e135846dbcf9782897c6d47917f358d1fc114a82e64'
NAMES=('raw','volume60','dispersion60')

def intensity(flow):
    values(flow)
    a,b=flow[18],flow[21]
    if a<0 or not 0<=b<=.5:raise ValueError('Invalid causal volume or standard deviation')
    return dict(volume60=a,dispersion60=b)

def support_x(o,v):
    return [*o['x'][:8],v]

def fit_support(rows,src,name):
    x={0:[],1:[]};y={0:[],1:[]};w={0:[],1:[]}
    for r in rows:
        for v in (0,1):
            group=[o for o in r['options'] if o['won']==v]
            for o in group:
                if o['supported'] not in (False,True):raise ValueError('Invalid support label')
                x[v].append(support_x(o,src[r['close']][name]))
                y[v].append(int(o['supported']));w[v].append(1/len(group))
    m={v:binary(x[v],y[v],w[v]) for v in (0,1)}
    if any(q is None for q in m.values()):raise ValueError('Insufficient earlier support states')
    return m[1],m[0]

def project(rows,src,models):
    out={k:[] for k in NAMES}
    for r in rows:
        x=market_inputs(r,8);opts={k:[] for k in NAMES}
        if x is not None:
            p=sigmoid(x[0])
            for o in r['options']:
                z=p if o['side']=='yes' else 1-p
                for k,(w,l) in models.items():
                    v=o['x'][:8] if k=='raw' else support_x(o,src[r['close']][k])
                    s,q=decode(z,predict_binary(w,v),predict_binary(l,v))
                    opts[k].append(dict(o,s=s,p=q))
        for k in NAMES:out[k].append(dict(r,options=opts[k]))
    return out

def describe(pred,reference):
    if json.loads(json.dumps(replay(pred['raw'])))!=reference['results']['raw']['replay']:
        raise ValueError('M185 raw exact comparator mismatch')
    return dict(results={k:summarize(v) for k,v in pred.items()},
                paired_value={k:paired(pred['raw'],pred[k]) for k in NAMES if k!='raw'})

def run(root,prior,reference):
    rows,src,ev,cov=load(root,intensity)
    if cov!=reference['source_archive'] or cov!=prior['source_archive'] or len(rows)!=prior['matched']:
        raise ValueError('M182/M185 source mismatch')
    out=dict(scope='Historical causal 60s trade intensity in outcome-specific acquisition support models; market forecast unchanged; no independent holdout or actual fills.',
             source_archive=cov,prior_sha=M182_SHA,reference_sha=M185_SHA,matched=len(rows),blocks={},continuous={},
             authorizes_orders=False,authorizes_promotion=False,no_trade=dict(trades=0,pnl=0.))
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in rows];allpred={k:[] for k in NAMES}
        for lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b]
            old=prior['blocks'][lo][fee]
            if len(tr)!=old['train'] or len(ta)!=old['target'] or 'qualification' in old:raise ValueError('M182 cohort mismatch')
            m=fit_reverse(tr,8)
            if m is None:raise ValueError('Earlier baseline fit not qualified')
            _,_,w,l=m
            models={'raw':(w,l),**{k:fit_support(tr,src,k) for k in NAMES[1:]}}
            pred=project(ta,src,models);block=describe(pred,reference['blocks'][lo][fee]);out['blocks'].setdefault(lo,{})[fee]=block
            for k in NAMES:allpred[k].extend(pred[k])
            print(lo,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],v['quality']['support_brier'],v['quality']['joint_net_mse']) for k,v in block['results'].items()},flush=True)
        out['continuous'][fee]=describe(allpred,reference['continuous'][fee])
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','m182-report','m185-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.m182_report,M182_SHA),checked(a.m185_report,M185_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
