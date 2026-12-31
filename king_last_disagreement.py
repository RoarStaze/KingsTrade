"""M201: fixed side-last-price prior and single fresh/last displacement."""
import argparse,math,json
from pathlib import Path
from king_quote_calibration import checked
from king_last_price_anchor import (last_logit,recover,broad,late,PRIOR_SHA,M190_SHA,M189_SHA,M197_SHA,NAMES)
from king_robust_month_anchor import batch_apply
from king_economic_anchor import fit_anchor
M200_SHA='44198eaeab0965b4fee5233aac4843a15c8756775b4dae134823fb7cc565d064'
NEW=('last_intercept','last_disagreement')

def design(o,use_diff):
    z=last_logit(o['price']);x=o['x'][0]
    if not math.isfinite(x):raise ValueError('Invalid causal fresh VWAP logit')
    return [z,x-z if use_diff else 0.,*([0.]*6)]

def transformed(rows,use_diff):
    return [dict(r,options=[dict(o,x=design(o,use_diff)) for o in r['options']]) for r in rows]

def extra(tr,base):
    out={}
    for k,use in zip(NEW,(False,True)):
        m=fit_anchor(transformed(tr,use),0)
        out[k]=recover(base,batch_apply(transformed(base,use),m))
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','m137-report','m190-report','m189-report','m197-report','m200-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    ref=checked(a.m200_report,M200_SHA);names=(*NAMES,*NEW)
    r=dict(scope='Historical prior-only side-last/fresh logit disagreement; no independent or actual fill evidence.',
           m137_sha=PRIOR_SHA,m190_sha=M190_SHA,m189_sha=M189_SHA,m197_sha=M197_SHA,m200_sha=M200_SHA,
           no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    r['broad480']=broad(a.archive_root,checked(a.m137_report,PRIOR_SHA),checked(a.m190_report,M190_SHA),extra,ref['broad480'],names)
    r['late240']=late(a.archive_root,checked(a.m189_report,M189_SHA),checked(a.m197_report,M197_SHA),extra,ref['late240'],names)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
