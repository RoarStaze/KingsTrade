"""M137: fixed monotone price calibration on historical budget-specific print support."""
import argparse,json,math
from datetime import datetime,timezone
from pathlib import Path
from statistics import mean
from king_pooled_joint import SPECS,stamp,make_row
from king_quote_calibration import checked
from king_debit_cap import FEE,resized
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,fit_binary,predict_binary
from king_reverse_factorization import summarize
from king_paired_walkforward import ts
from king_aug_micro_context import eligible_single,count_days

BLOCKS=(('March','2026-03-01','2026-04-01'),('April','2026-04-01','2026-05-01'),
        ('May','2026-05-01','2026-06-01'),('June','2026-06-01','2026-07-01'),
        ('July','2026-07-01','2026-08-01'),('August1_22','2026-08-01','2026-08-23'),
        ('August23_30','2026-08-23','2026-08-31'),('September','2026-09-23','2026-10-01'),
        ('November','2026-11-28','2026-12-03'))
NAMES=('factorized','raw_market','logistic_market','isotonic_market')

def price_samples(rows):
    x=[];y=[];w=[]
    for r in rows:
        valid=[o for o in r['options'] if o['supported']]
        for o in valid:
            if not math.isfinite(o['x'][0]) or o['won'] not in (0,1):raise ValueError('Invalid price calibration sample')
            x.append(o['x'][0]);y.append(o['won']);w.append(1/len(valid))
    return x,y,w

def sigmoid(v):
    if not math.isfinite(v):raise ValueError('Invalid market logit')
    return 1/(1+math.exp(-v)) if v>=0 else math.exp(v)/(1+math.exp(v))

def replace_probability(rows,predict):
    out=[]
    for r in rows:
        opts=[]
        for o in r['options']:
            p=float(predict(o['x'][0]))
            if not math.isfinite(p) or not 0<=p<=1:raise ValueError('Invalid calibrated probability')
            opts.append(dict(o,p=p))
        out.append(dict(r,options=opts))
    return out

def load(root):
    rows=[];ev={};seen=set();closes=set();cov={}
    for name,sha,lo,hi,count,_ in SPECS:
        path=root/('KalshiEdge_BTC_'+name+'.json' if name.startswith('Horizons') else 'KalshiEdge_BTC480_'+name+'.json')
        d=checked(path,sha);raw=[x for v in d['days'].values() for x in v['data']] if 'days' in d else d['data']
        if len(raw)!=count:raise ValueError('Unexpected signed archive count')
        n=0
        for item in raw:
            if isinstance(item,list):
                a,b=item
                if any(a['row'][k]!=b['row'][k] for k in ('close','receipt','ticker','y')):raise ValueError('Inconsistent paired record')
                item=a
            r=item['row'];ticker=r['ticker'];e=item['evidence'] if 'evidence' in item else d['evidence'][ticker]
            x=make_row(item,e,stamp(lo),stamp(hi))
            if ticker in seen or x['close'] in closes:raise ValueError('Duplicate archive market')
            seen.add(ticker);closes.add(x['close'])
            if x['options']:rows.append(x);ev[x['close']]=e;n+=1
        cov[name]=dict(markets=count,matched=n)
    return sorted(rows,key=lambda r:r['close']),ev,cov

def fit_calibrators(train):
    from sklearn.isotonic import IsotonicRegression
    x,y,w=price_samples(train)
    if len(y)<40 or min(sum(y),len(y)-sum(y))<20:return None
    if len(set(x))<2:return None
    log=fit_binary([[v] for v in x],y,w)
    iso=IsotonicRegression(increasing=True,out_of_bounds='clip',y_min=0.,y_max=1.).fit(x,y,sample_weight=w)
    if log is None:return None
    return log,iso

def dir_diagnostic(rows):
    z=[]
    for r in rows:
        if not r['options']:continue
        o=r['options'][0];p=sigmoid(o['x'][0])
        z.append((int((p>=.5)==bool(o['won'])),(p-o['won'])**2))
    return dict(markets=len(z),accuracy=mean(v[0] for v in z) if z else None,brier=mean(v[1] for v in z) if z else None)

def cond_accuracy(rows):
    a=[]
    for r in rows:
        v=[int((o['p']>=.5)==bool(o['won'])) for o in r['options'] if o['supported']]
        if v:a.append(mean(v))
    return dict(markets=len(a),accuracy=mean(a) if a else None)

def summary(pred):
    out={}
    for k,v in pred.items():out[k]=dict(summarize(v),supported_direction=cond_accuracy(v))
    return dict(results=out,paired={k:paired(pred['factorized'],pred[k]) for k in NAMES if k!='factorized'})

def run(root):
    rows,ev,cov=load(root)
    out=dict(scope='Fixed blockwise earlier-only 480s historical conditional price calibration; print support proxies, no actual fills or independent holdout.',
        archive_coverage=cov,blocks={},continuous={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        allpred={k:[] for k in NAMES}
        # Recompute original size-specific support before using it in any fitting.
        r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);train=[p for p in r if p['options'] and eligible_single(p,a)];target=[p for p in r if a<=p['close']<b]
            n=sum(bool(p['options']) for p in target);nd=count_days([p for p in target if p['options']])
            block=dict(train=len(train),train_days=count_days(train),evaluation_markets=len(target),eligible_market_options=n,evaluation_days=nd)
            out['blocks'].setdefault(tag,{})[fee]=block
            if len(train)<1000 or count_days(train)<7 or n<200 or nd<4:
                block['qualification']='INSUFFICIENT_MATCHED_COVERAGE';continue
            models=fit_calibrators(train)
            if models is None:block['qualification']='INSUFFICIENT_CONDITIONAL_LABELS';continue
            log,iso=models;model=fit(train,8);factorized=probabilities(target,model)
            pred=dict(factorized=factorized,raw_market=replace_probability(factorized,sigmoid),
                      logistic_market=replace_probability(factorized,lambda x:predict_binary(log,[x])),
                      isotonic_market=replace_probability(factorized,lambda x:iso.predict([x])[0]))
            block.update(summary(pred),raw_market_direction=dir_diagnostic(target))
            for k in NAMES:allpred[k].extend(pred[k])
            print(tag,fee,len(train),len(target),{k:{x:v['replay'][x] for x in ('supported','wins','pnl','drawdown')} for k,v in block['results'].items()},flush=True)
        if allpred['factorized']:out['continuous'][fee]=summary(allpred)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root)
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
