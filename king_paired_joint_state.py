"""M80: coherent joint-state model for historical paired value research."""
import argparse,json,math
from pathlib import Path
from collections import defaultdict,Counter
from king_paired_joint import parse,replay_pairs
from king_paired_walkforward import BLOCKS,eligible,days,ts
from king_checkpoint_replay import SOURCE_SHA,HORIZONS,MODES
from king_quote_calibration import checked
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities,quality,diagnostic
from king_common_dynamics import paired

def label(o):return 0 if not o['supported'] else 2 if o['won'] else 1
def decode(q):
    if len(q)!=3 or any(not math.isfinite(v) or not 0<=v<=1 for v in q) or abs(sum(q)-1)>1e-6:
        raise ValueError('Invalid joint state probabilities')
    s=float(q[1]+q[2]);p=float(q[2]/s) if s else 0.
    return min(1.,s),p

def fit_joint(rows):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    xs=[];ys=[];w=[]
    for r in rows:
        for o in r['options']:
            xs.append(o['x']);ys.append(label(o));w.append(1/len(r['options']))
    if any(Counter(ys)[k]<20 for k in (0,1,2)):return None
    m=make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=1000))
    m.fit(xs,ys,logisticregression__sample_weight=w)
    if list(m.classes_)!=[0,1,2]:raise ValueError('Invalid joint class order')
    return m

def predict(rows,m):
    r=[]
    for row in rows:
        o=[]
        for x in row['options']:
            s,p=decode(m.predict_proba([x['x']])[0])
            o.append(dict(x,s=s,p=p))
        r.append(dict(row,options=o))
    return r

def cohort_blocks(root):
    data=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if data['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    items=[parse(v) for day in data['days'].values() for v in day['data']]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    items=sorted(items,key=lambda x:x[2][0]['close']);parts=defaultdict(list)
    matched=[p for _,_,p in items if all(r['options'] for r in p)]
    for _,k,p in items:
        if k is not None and all(r['options'] for r in p):parts[k].append(p)
    if [len(parts[k]) for k in ('train','validation','later')]!=[939,382,563]:raise ValueError('Original cohort mismatch')
    blocks={'static_validation':(parts['train'],parts['validation']),'static_later':(parts['train'],parts['later'])}
    for lo,hi in BLOCKS:
        a,b=ts(lo),ts(hi);train=[p for p in matched if eligible(p,a)];target=[p for p in matched if a<=p[0]['close']<b]
        if len(train)<500 or days(train)<7 or len(target)<200 or days(target)<4:raise ValueError('Insufficient original fold coverage')
        blocks['expanding_'+lo]=(train,target)
    return blocks

def run(root):
    blocks=cohort_blocks(root)
    out=dict(scope='Fixed joint-state model on reused paired historical print supports; no actual fills or independent holdout.',blocks={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for k,(train,target) in blocks.items():
        m=[fit_fixed([p[i] for p in train]) for i in (0,1)];j=[fit_joint([p[i] for p in train]) for i in (0,1)]
        o=dict(train=len(train),markets=len(target))
        out['blocks'][k]=o
        if any(x is None for x in j):o['qualification']='INSUFFICIENT_JOINT_STATES';continue
        a=[probabilities([p[i] for p in target],m[i]) for i in (0,1)];b=[predict([p[i] for p in target],j[i]) for i in (0,1)]
        a_pair=list(zip(*a));b_pair=list(zip(*b))
        o['results']={name:{k:replay_pairs(rs,ix) for k,ix in MODES.items()} for name,rs in (('factorized',a_pair),('joint_state',b_pair))}
        o['quality']={name:{str(h):quality(rs) for h,rs in zip(HORIZONS,pred)} for name,pred in (('factorized',a),('joint_state',b))}
        o['diagnostic']={name:{str(h):diagnostic(rs) for h,rs in zip(HORIZONS,pred)} for name,pred in (('factorized',a),('joint_state',b))}
        o['paired']={str(h):paired(x,y) for h,x,y in zip(HORIZONS,a,b)}
        print(k,len(train),len(target),{n:{z:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected')} for z,v in rs.items()} for n,rs in o['results'].items()},flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
