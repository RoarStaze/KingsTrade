"""M171: fixed market-logit intercept-only forecast attribution."""
import argparse,json,math
from pathlib import Path
import numpy as np
from scipy.optimize import brentq
from scipy.special import expit
from king_octnov_usd_forecast import align,load,BLOCKS,SOURCE_SHA
from king_octnov_flow_anchor import attach_flow,features
from king_quote_calibration import checked
from king_paired_walkforward import ts
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_source_direction import scores
from king_coinflip_diagnostic import band,BANDS,paired_bootstrap
PRIOR_SHA='e4c2423ffb5a5f82f4acc028f776a4a9f7dd211a618970c69da7ca582cb23810'
NAMES=('raw','intercept','usd_anchor','flow_anchor')

def fit_intercept(x,y):
    x=np.asarray(x,float);y=np.asarray(y,float)
    if len(y)<40 or min(y.sum(),len(y)-y.sum())<10 or not np.isfinite(x).all() or not np.isin(y,(0,1)).all() or x.shape!=y.shape:
        raise ValueError('Invalid earlier intercept population')
    def fun(b):return float(np.sum(expit(x+b)-y)+60*b)
    lim=len(y)/60+1
    return float(brentq(fun,-lim,lim))

def describe(rows):
    y=[r['yes'] for r in rows];d=[r['day'] for r in rows];p=[r['raw'] for r in rows];i=[r['intercept'] for r in rows]
    return dict(count=len(rows),scores={k:scores(y,[r[k] for r in rows]) for k in NAMES},
                paired={k:paired_bootstrap(y,[r[k] for r in rows],p,d) for k in NAMES if k!='raw'},
                paired_vs_intercept={k:paired_bootstrap(y,[r[k] for r in rows],i,d) for k in ('usd_anchor','flow_anchor')})

def run(path,prior):
    rows=attach_flow(load(path),path);mr=align(rows)
    if (len(rows),len(mr))!=(prior['count'],prior['matched']):raise ValueError('M170 archive mismatch')
    out=dict(scope='Archived forecast-only intercept attribution, reused historical labels; not actual fills.',source_sha=SOURCE_SHA,prior_sha=PRIOR_SHA,blocks={},authorizes_orders=False,authorizes_promotion=False);allpred=[]
    for lo,hi in BLOCKS:
        if lo not in prior['blocks']:continue
        a,b=ts(lo),ts(hi);tr=[r for r in mr if r['close']<a and r['receipt']<a-1800];ta=[r for r in mr if a<=r['close']<b]
        y=[r['yes'] for r in tr];shift=fit_intercept([r['logit'] for r in tr],y)
        mod={k:fit_anchor([features(r,k) for r in tr],y) for k in ('usd_anchor','flow_anchor')}
        pred=[dict(r,intercept=float(expit(r['logit']+shift)),**{k:anchor_predict(features(r,k),m) for k,m in mod.items()}) for r in ta]
        q=describe(pred);ref=prior['blocks'][lo]
        for k in ('raw','usd_anchor','flow_anchor'):
            if q['scores'][k]!=ref['scores'][k]:raise ValueError('M170 exact score comparator mismatch')
        out['blocks'][lo]=dict(shift=shift,**q);allpred.extend(pred)
        print(lo,shift,{k:v['accuracy'] for k,v in q['scores'].items()},flush=True)
    q=describe(allpred)
    for k in ('raw','usd_anchor','flow_anchor'):
        if q['scores'][k]!=prior['overall']['scores'][k]:raise ValueError('M170 exact overall comparator mismatch')
    out['overall']=q;out['bands']={k:describe([r for r in allpred if band(r['raw'])==k]) for k in BANDS}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
