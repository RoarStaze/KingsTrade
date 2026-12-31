"""M202 historical research: normalize two recorded pre-checkpoint prices."""
import argparse,json,math
from pathlib import Path
from king_quote_calibration import checked
from king_last_price_anchor import (
    last_logit, recover, broad, late, load, sigmoid, transform as last_transform,
    PRIOR_SHA,M190_SHA,M189_SHA,M197_SHA,NAMES,SOURCE_SHA,parse)
from king_last_disagreement import M200_SHA
from king_robust_month_anchor import batch_apply
from king_economic_anchor import fit_anchor
from king_conditional_price_band import conditional_scores

NEW=('coherent_raw','coherent_anchor')

def paired_prior(options):
    prices={}
    for o in options:
        side=o['side'];price=o['price']
        if side not in ('yes','no') or side in prices:
            raise ValueError('Invalid or duplicate source side')
        last_logit(price)
        prices[side]=price-.01
    if len(prices)==2:
        z=math.log(prices['yes']/prices['no'])
        return {'yes':z,'no':-z}
    return {s:last_logit(o['price']) for s in prices for o in options if o['side']==s}

def index_priors(rows):
    out={}
    for r in rows:
        if r['close'] in out:raise ValueError('Duplicate original market')
        out[r['close']]=(paired_prior(r['options']),{o['side']:o['price'] for o in r['options']})
    return out

def transform(rows,index):
    out=[]
    for r in rows:
        z,prices=index[r['close']]
        opts=[]
        for o in r['options']:
            if o['side'] not in z or o['price']!=prices[o['side']]:
                raise ValueError('Original side price mismatch')
            opts.append(dict(o,x=[z[o['side']],*o['x'][1:]]))
        out.append(dict(r,options=opts))
    return out

def make_extra(index,coverage):
    def extra(tr,base):
        transformed=transform(base,index)
        raw=[dict(r,options=[dict(o,p=sigmoid(o['x'][0])) for o in r['options']]) for r in transformed]
        out=dict(coherent_raw=recover(base,raw),
                 coherent_anchor=recover(base,batch_apply(transformed,fit_anchor(transform(tr,index),0))))
        matched=lambda rows:[r for r in rows if len(index[r['close']][0])==2]
        matched_base=matched(base)
        last=[dict(r,options=[dict(o,p=sigmoid(last_logit(o['price']))) for o in r['options']]) for r in matched_base]
        coverage.append(dict(first_close=base[0]['close'],last_close=base[-1]['close'],
                             train=len(tr),train_both=len(matched(tr)),evaluation=len(base),evaluation_both=len(matched_base),
                             matched_conditionals=dict(last_raw=conditional_scores(last),coherent_raw=conditional_scores(matched(out['coherent_raw'])))))
        return out
    return extra

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','m137-report','m190-report','m189-report','m197-report','m200-report','output'):
        p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    ref=checked(a.m200_report,M200_SHA);names=(*NAMES,*NEW)
    original,_,_=load(a.archive_root)
    d=checked(a.archive_root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    pairs=[parse(v) for day in d['days'].values() for v in day['data']]
    if len(pairs)!=1892 or len({x[0] for x in pairs})!=1892:raise ValueError('Unexpected paired universe')
    coverage={'broad480':[],'late240':[]}
    r=dict(scope='Reused historical two-side pre-decision price prior. Original sides normalized before fee resizing; one-side fallback. No independent evidence or actual fills.',
           m137_sha=PRIOR_SHA,m190_sha=M190_SHA,m189_sha=M189_SHA,m197_sha=M197_SHA,m200_sha=M200_SHA,
           no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False,coverage=coverage)
    r['broad480']=broad(a.archive_root,checked(a.m137_report,PRIOR_SHA),checked(a.m190_report,M190_SHA),make_extra(index_priors(original),coverage['broad480']),ref['broad480'],names)
    r['late240']=late(a.archive_root,checked(a.m189_report,M189_SHA),checked(a.m197_report,M197_SHA),make_extra(index_priors([x[2][1] for x in pairs]),coverage['late240']),ref['late240'],names)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
