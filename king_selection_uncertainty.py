"""M215: joint retrospective bootstrap of fixed July candidate daily nets."""
import argparse,json,math
from pathlib import Path
import numpy as np
from king_quote_calibration import checked
from king_envelope_stress import M108_SHA,M189_SHA,M192_SHA

DAYS=tuple(str(i) for i in range(20642,20655))
SCALE=100000
DRAWS=100000
SEED=215

def resample(n,block,draws,seed):
    if not 1<=block<=n or draws<1:raise ValueError('Invalid resampling size')
    starts=np.random.default_rng(seed).integers(0,n,size=(draws,(n+block-1)//block))
    return ((starts[:,:,None]+np.arange(block))%n).reshape(draws,-1)[:,:n]

def analyze(x,block,draws=DRAWS):
    if x.ndim!=2 or x.shape[1]==0 or not np.issubdtype(x.dtype,np.integer):
        raise ValueError('Expected aligned integer daily totals')
    n,k=x.shape
    totals=x.sum(axis=0);top=int(np.argmax(totals));best=int(totals[top])
    centered=x[resample(n,block,draws,SEED)].sum(axis=1)-totals
    maximum=centered.max(axis=1)
    critical=int(np.sort(maximum)[math.ceil(.95*draws)-1])
    return dict(block_days=block,draws=draws,best_index=top,best_net=best/SCALE,
        naive_tail=(1+int(np.count_nonzero(centered[:,top]>=best)))/(draws+1),
        joint_tail=(1+int(np.count_nonzero(maximum>=best)))/(draws+1),
        common_deviation_95=critical/SCALE,
        simultaneous_lower=[int(v-critical)/SCALE for v in totals],
        individual_lower=[(int(v)-int(np.sort(centered[:,i])[math.ceil(.95*draws)-1]))/SCALE for i,v in enumerate(totals)])

def daily(r):
    d=r['daily_net']
    if set(d)!=set(DAYS) or r['markets']!=1226:raise ValueError('Exact daily cohort mismatch')
    x=np.array([round(d[k]*SCALE) for k in DAYS],dtype=np.int64)
    if not all(math.isfinite(d[k]) and abs(d[k]*SCALE-int(v))<1e-7 for k,v in zip(DAYS,x)):
        raise ValueError('Unexpected daily precision')
    if x.sum()!=round(r['pnl']*SCALE):raise ValueError('Daily totals mismatch')
    return x

def run(m108,m189,m192):
    names=[];cols=[]
    for fee in ('cent','centicent'):
        a=m108['results'][fee];b=m192['fees'][fee]['mixed']
        l=b['quantity']['late_only'];q=m189['fees'][fee]['results']['quantity']['replay']
        if any(l[z]!=q[z] for z in ('daily_net','pnl','supported','wins','markets')):
            raise ValueError('M189 late exact replay mismatch')
        variants={'m108_480':a['480'],'m108_first':a['first'],
            'm189_quantity':l,'m192_quantity_first':b['quantity']['first'],
            'm192_squared_first':b['quantity_squared']['first']}
        for k,r in variants.items():
            names.append(f'{fee}:{k}');cols.append(daily(r))
    x=np.column_stack(cols)
    return dict(scope='Exploratory selection uncertainty for ten reused July appearances only; not formal inference over the full search, independent holdout or actual fills.',
        days=list(DAYS),models=names,observed_net=(x.sum(axis=0)/SCALE).tolist(),
        unique_daily_vectors=len({tuple(c) for c in cols}),
        results={str(b):analyze(x,b) for b in (1,3)},no_trade_net=0,
        authorizes_orders=False,authorizes_promotion=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('m108-report','m189-report','m192-report','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private report required')
    r=run(checked(a.m108_report,M108_SHA),checked(a.m189_report,M189_SHA),checked(a.m192_report,M192_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps(r,indent=2))
if __name__=='__main__':main()
