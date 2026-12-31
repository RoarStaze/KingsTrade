"""M153: fixed, shrunk volatility-regime conditional source distribution."""
import argparse,json,math,hashlib
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
from king_quote_calibration import checked
from king_source_sequence import BAR_SHA,CASES,load_bars,eligible_training,market_decision_day
from king_source_distribution import source_samples,distribution,empirical,THRESHOLDS,threshold_scores

PRIOR_SHA='738a954d72c35011647f57d9fd4c22446be0021c61d6df11b42fa774a769f8d3'
NAMES=('empirical','gaussian','student5','regime')

def regime(bars,t):
    v=[bars.get(t-15*i) for i in range(127,-1,-1)]
    if any(x is None or x[0] is None for x in v):return None
    r=np.diff(np.log([x[0] for x in v]))
    return int(np.std(r[-8:],ddof=1)>np.std(r,ddof=1))

def shrink(local,pooled,n):
    if n<0:raise ValueError('Invalid regime weight')
    w=n/(n+1000.)
    return w*local+(1-w)*pooled

def summarize(rows):
    return {k:threshold_scores([r['z'] for r in rows],[r[k] for r in rows]) for k in NAMES}

def evaluate(bars,prior,h):
    starts,z=source_samples(bars,h)
    if len(starts)!=prior['training_candidates']:raise ValueError('Original source anchors changed')
    reg=np.asarray([regime(bars,int(t)) for t in starts],dtype=np.int64)
    groups=defaultdict(list)
    for r in prior['matched_rows']:
        d=market_decision_day(r['close'],h)
        if r['decision_day']!=d or r['decision']!=r['close']-h:raise ValueError('Prior clock mismatch')
        groups[d].append(r)
    rows=[];cov={}
    for d,rr in sorted(groups.items()):
        a,n,nd=distribution(starts,z,d,h)
        if a is None:raise ValueError('Prior day unqualified')
        key=datetime.fromtimestamp(d,timezone.utc).date().isoformat()
        if hashlib.sha256(a.astype('<f8').tobytes()).hexdigest()!=prior['coverage'][key]['sorted_sha']:raise ValueError('Prior distribution mismatch')
        eligible=eligible_training(starts,h,d);original=empirical(a,THRESHOLDS)
        local={k:np.sort(z[eligible&(reg==k)]) for k in (0,1)}
        pred={k:shrink(empirical(v,THRESHOLDS) if len(v) else original,original,len(v)).tolist() for k,v in local.items()}
        cov[key]=dict(train=n,earlier_days=nd,train_low=len(local[0]),train_high=len(local[1]),target_low=0,target_high=0)
        for r in rr:
            if not np.array_equal(original,np.array(r['empirical'])):raise ValueError('Original threshold forecasts changed')
            g=regime(bars,r['decision'])
            if g is None:raise ValueError('Original rolling regime missing')
            cov[key]['target_high' if g else 'target_low']+=1
            rows.append(dict(r,regime_id=g,regime=pred[g]))
    overall=summarize(rows)
    for k in NAMES[:-1]:
        if overall[k]!=prior['overall'][k]:raise ValueError('Prior score reproduction mismatch')
    r=overall['regime'];gate=bool(r['count'] and all(r[k]<overall[m][k] for k in ('brier','logloss') for m in NAMES[:-1]))
    return dict(horizon_seconds=h,coverage=cov,overall=overall,source_gate=gate,daily={
        datetime.fromtimestamp(d,timezone.utc).date().isoformat():summarize([r for r in rows if r['decision_day']==d]) for d in sorted({v['decision_day'] for v in rows})},matched_rows=rows)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('manifest','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    b=load_bars(a.manifest);p=checked(a.prior_report,PRIOR_SHA)
    r=dict(scope='Historical source-only regime distribution, not BRTI/settlement or economic profit.',prior_sha=PRIOR_SHA,bar_sha=BAR_SHA,cases={})
    for k,_,_,h in CASES:
        r['cases'][k]=evaluate(b,p['cases'][k],h)
        print(k,{k:(v['brier'],v['logloss']) for k,v in r['cases'][k]['overall'].items()},'source_gate',r['cases'][k]['source_gate'],flush=True)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
