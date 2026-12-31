"""M199: market-prior anchored day experts at 240s, offline research only."""
import argparse,json
from pathlib import Path
import numpy as np
from scipy.special import expit
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities
from king_debit_cap import FEE,resized,replay
from king_economic_anchor import fit_anchor,apply_anchor
from king_robust_day_anchor import prior_day_groups
from king_month_experts import aggregates,describe
from king_frozen_economic_weight import PRIOR_SHA as M189_SHA
M197_SHA='e72dc27bf87c41e071f137b8a011450579d5c01e4db26160ce8820b97c8699ae'
NAMES=('factorized','pooled_anchor','mean','median','lower_quartile')

def expert_matrix(models,x):
    x=np.asarray(x,float)
    if x.ndim!=2 or x.shape[1]!=8 or not np.isfinite(x).all():raise ValueError('Invalid expert features')
    pred=[]
    for sc,b in models:
        z=np.column_stack([np.ones(len(x)),sc.transform(x[:,1:])]);pred.append(expit(x[:,0]+z@b))
    return np.vstack(pred)

def expert_rows(rows,models):
    x=[o['x'][:8] for r in rows for o in r['options']]
    if not x:return {k:[dict(r,options=[]) for r in rows] for k in NAMES[2:]}
    a=aggregates(expert_matrix(models,x));out={k:[] for k in a};j=0
    for r in rows:
        v=r['options']
        for k,p in a.items():out[k].append(dict(r,options=[dict(o,p=float(p[j+i])) for i,o in enumerate(v)]))
        j+=len(v)
    if j!=len(x):raise ValueError('Unmatched expert forecasts')
    return out

def run(root,late,prior):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Earlier-day market anchored settlement experts on reused July data; no independent evidence or actual fills.',
             source_sha=SOURCE_SHA,m197_sha=M197_SHA,m189_sha=M189_SHA,fees={},no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        pred={k:[] for k in NAMES};allbase=[];coverage={}
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo);tr0=[p for p in orig if eligible(p,t)];ta0=[p for p in orig if t<=p[0]['close']<t+86400]
            if len(tr0)<500 or days(tr0)<7:raise ValueError('Insufficient earlier coverage')
            tr=[resized(p[1],ev[p[1]['close']],fee) for p in tr0];tr=[p for p in tr if p['options']]
            ta=[resized(p[1],ev[p[1]['close']],fee) for p in ta0]
            if dict(train=len(tr),matched=len(ta))!=late['fees'][fee]['coverage'][lo]:raise ValueError('M189 cohort mismatch')
            base=probabilities(ta,fit_fixed(tr));allbase.extend(base)
            groups=prior_day_groups(tr,t);info=dict(groups=sorted(groups),matched=len(ta));ref=prior['fees'][fee]['coverage'][lo]
            if any(info[k]!=ref[k] for k in info):raise ValueError('M197 group coverage mismatch')
            if len(groups)<5:
                if 'qualification' not in ref:raise ValueError('M197 qualification mismatch')
                coverage[lo]=dict(info,qualification=ref['qualification']);continue
            pool=apply_anchor(base,fit_anchor(tr,0));models=[fit_anchor(groups[k],0) for k in sorted(groups)]
            p=dict(factorized=base,pooled_anchor=pool,**expert_rows(base,models));coverage[lo]=info
            for k in NAMES:pred[k].extend(p[k])
            print(lo,fee,{k:(replay(v)['supported'],replay(v)['wins'],replay(v)['pnl']) for k,v in p.items()},flush=True)
        if json.loads(json.dumps(replay(allbase)))!=prior['fees'][fee]['all_base']:raise ValueError('M197 exact full baseline mismatch')
        for k in ('factorized','pooled_anchor'):
            if json.loads(json.dumps(replay(pred[k])))!=prior['fees'][fee]['continuous']['results'][k]['replay']:raise ValueError('M197 exact anchor control replay mismatch')
        out['fees'][fee]=dict(coverage=coverage,continuous=describe(pred,"pooled_anchor"))
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','m189-report','m197-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.m189_report,M189_SHA),checked(a.m197_report,M197_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
