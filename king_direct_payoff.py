"""M72: fixed direct net-payoff regression on private historical evidence."""
from pathlib import Path
import argparse,json,math
from statistics import mean
from collections import defaultdict
from king_pooled_joint import load_parts, fit_fixed
from king_joint_depth import probabilities,replay_joint,quality,diagnostic,QTY,MARGIN
from king_adverse_value import joint_ev
from structural import paired_ci

def payoff(o):
    return (o['won']-o['cost']) if o['supported'] else 0.

def bound(value,cost):
    if not all(math.isfinite(v) for v in (value,cost)) or not 0<cost<1:
        raise ValueError('Invalid payoff or acquisition cost')
    return min(1-cost,max(-cost,value))

def fit_direct(rows):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import Ridge
    xs=[];ys=[];weights=[]
    for r in rows:
        for o in r['options']:
            xs.append(o['x']);ys.append(payoff(o))
            weights.append(1/len(r['options']))
    return make_pipeline(StandardScaler(),Ridge(alpha=50)).fit(xs,ys,ridge__sample_weight=weights)

def direct_preds(rows,model):
    return [dict(r,options=[dict(o,direct=bound(float(v),o['cost'])) for o,v in zip(r['options'],model.predict([o['x'] for o in r['options']]))]) if r['options'] else r for r in rows]

def select(opts,balance):
    if not math.isfinite(balance) or balance<=0:return None
    picks=[]
    for o in opts:
        e=o['direct'];c=o['cost'];p=o['p']
        if not math.isfinite(p) or not 0<=p<=1 or bound(e,c)!=e:
            raise ValueError('Invalid conditional probability or payoff estimate')
        cond=p-c
        if e<MARGIN or cond<MARGIN:continue
        if QTY*c>min(balance,balance*min(.02,.25*cond/(1-c))):continue
        picks.append(o)
    return max(picks,key=lambda o:(o['direct'],o['side']),default=None)

def replay(rows):
    balance=peak=2000.;available=-math.inf;intents=filled=wins=0;spent=dd=expected=0.;daily=defaultdict(float)
    for r in rows:
        daily[int(r['close']//86400)]+=0.
        if r['at']<=available:continue
        x=select(r['options'],balance)
        if not x:continue
        intents+=1;expected+=QTY*x['direct']
        if not x['supported']:continue
        filled+=1;wins+=x['won'];spent+=QTY*x['cost']
        net=QTY*(x['won']-x['cost']);balance+=net;daily[int(r['close']//86400)]+=net
        peak=max(peak,balance);dd=max(dd,peak-balance);available=r['receipt']
    return dict(markets=len(rows),intents=intents,supported=filled,wins=wins,pnl=round(balance-2000,4),expected=round(expected,4),spent=round(spent,4),drawdown=round(dd,4),positive_days=sum(x>0 for x in daily.values()),daily_net=dict(daily))

def diag(rows):
    rec=[]
    for r in rows:
        options=[o for o in r['options'] if o['direct']>0]
        if not options:continue
        o=max(options,key=lambda o:(o['direct'],o['side']))
        rec.append(dict(observed=r['close'],edge=o['direct'],supported=o['supported'],won=o['won'],net=payoff(o)))
    def stats(group):
        days=len({int(r['observed']//86400) for r in group})
        return dict(n=len(group),wins=sum(x['won'] for x in group if x['supported']),supported=sum(x['supported'] for x in group),days=days,net_per_unit=mean(x['net'] for x in group) if group else None,mean_expected_joint=mean(x['edge'] for x in group) if group else None,interval=paired_ci(group,[x['net'] for x in group]) if days>=5 else None)
    return dict(all=stats(rec),supported=stats([x for x in rec if x['supported']]))

def direct_quality(rows):
    rs=[];ps=[];ys=[];ds=[]
    for r in rows:
        if not r['options']:continue
        actual=[payoff(o) for o in r['options']]
        pred=[o['direct'] for o in r['options']]
        factored=[joint_ev(o['s'],o['s']*o['p'],o['cost']) for o in r['options']]
        a=mean((x-y)**2 for x,y in zip(actual,pred));b=mean((x-y)**2 for x,y in zip(actual,factored))
        rs.append(dict(observed=r['close']));ps.append(mean(pred));ys.append(mean(actual));ds.append(a-b)
    return dict(markets=len(rs),mean_predicted=mean(ps),mean_actual=mean(ys),mse_delta_vs_factored=mean(ds),paired_delta_interval=paired_ci(rs,ds) if len({int(r['observed']//86400) for r in rs})>=5 else None)

def run(root):
    parts,cov=load_parts(root);train=sorted(parts['train'],key=lambda r:r['close']);f=fit_fixed(train);d=fit_direct(train)
    out=dict(scope='Fixed direct payoff vs factored on reused historical print support; no actual fills, orders, independent holdout.',coverage=cov,training=len(train),results={},quality={},diagnostic={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for k in ('aug1_22','aug23_30','sept','nov'):
        fs=probabilities(sorted(parts[k],key=lambda r:r['close']),f);ds=direct_preds(fs,d)
        out['results'][k]=dict(factored=replay_joint(fs),direct=replay(ds))
        out['quality'][k]=dict(factored=quality(fs),direct=direct_quality(ds))
        out['diagnostic'][k]=dict(factored=diagnostic(fs),direct=diag(ds))
        print(k,{a:{b:v[b] for b in ('intents','supported','wins','pnl','spent','drawdown','expected')} for a,v in out['results'][k].items()},out['quality'][k]['direct'],flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():
        raise ValueError('Use a new private external output path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
