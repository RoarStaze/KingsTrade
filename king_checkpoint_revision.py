"""M203 offline paired-checkpoint conditional probability revision study."""
import argparse,json,math
from pathlib import Path
from king_quote_calibration import checked
from king_last_price_anchor import late,recover,parse,SOURCE_SHA,M189_SHA,M197_SHA,NAMES
from king_last_disagreement import M200_SHA
from king_coherent_last import paired_prior,index_priors,make_extra,NEW as COHERENT
from king_economic_anchor import fit_anchor
from king_robust_month_anchor import batch_apply
M202_SHA='abd8825cba99095fc64ed61d07e3b848171a2ad238ced6aec56ba6464e803705'
NEW=('current_reduced','checkpoint_revision')

def snapshot(options):
    prior=paired_prior(options)
    out={}
    for o in options:
        x=o['x']
        if len(x)!=8 or not all(math.isfinite(v) for v in x):
            raise ValueError('Invalid snapshot features')
        out[o['side']]=(prior[o['side']],x[0],x[4],o['price'])
    return out

def index_revisions(pairs):
    index={}
    for _,_,pair in pairs:
        a,b=pair
        if (a['close']!=b['close'] or a['receipt']!=b['receipt'] or
            a['close']-a['at']!=480 or b['close']-b['at']!=240 or
            not a['at']<b['at']<b['close']<b['receipt'] or b['close'] in index):
            raise ValueError('Invalid paired snapshot clocks')
        if not a['options'] or not b['options']:continue
        early,current=snapshot(a['options']),snapshot(b['options'])
        features={}
        for side,(z,v,g,price) in current.items():
            if side in early:ez,ev,eg,_=early[side]
            else:
                opposite='no' if side=='yes' else 'yes'
                ez,ev,eg,_=early[opposite]
                ez,ev,eg=-ez,-ev,-eg
            features[side]=(z,v,g,price,z-ez,v-ev,g-eg)
        index[b['close']]=features
    return index

def transform(rows,index,use_revision):
    result=[]
    for r in rows:
        opts=[]
        for o in r['options']:
            z,v,g,price,dz,dv,dg=index[r['close']][o['side']]
            x=o['x']
            if o['price']!=price or x[0]!=v or x[4]!=g:raise ValueError('Unmatched current feature')
            opts.append(dict(o,x=[z,v-z,g,x[5],x[7],*( [dz,dv,dg] if use_revision else [0.,0.,0.])]))
        result.append(dict(r,options=opts))
    return result

def run(root,r189,r197,r200,r202):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    pairs=[parse(v) for day in d['days'].values() for v in day['data']]
    if len(pairs)!=1892 or len({x[0] for x in pairs})!=1892 or len({x[2][0]['close'] for x in pairs})!=1892:
        raise ValueError('Unexpected paired universe')
    index=index_revisions(pairs);coverage=[]
    coherent=make_extra(index_priors([x[2][1] for x in pairs]),coverage)
    def extra(tr,base):
        result=coherent(tr,base)
        for k,use in zip(NEW,(False,True)):
            model=fit_anchor(transform(tr,index,use),0)
            result[k]=recover(base,batch_apply(transform(base,index,use),model))
        return result
    scores=late(root,r189,r197,extra,r200['late240'],(*NAMES,*COHERENT,*NEW))
    for fee,v in scores.items():
        for name in (*NAMES,*COHERENT):
            if json.loads(json.dumps(v['results'][name]))!=r202['late240'][fee]['results'][name]:
                raise ValueError('Exact M202 comparator mismatch')
    return dict(scope='Reused historical matched snapshots, 240s only, earlier support and outcome excluded from features. No independent evidence or actual fills.',
        m189_sha=M189_SHA,m197_sha=M197_SHA,m200_sha=M200_SHA,m202_sha=M202_SHA,
        indexed_markets=len(index),coverage=coverage,late240=scores,no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','m189-report','m197-report','m200-report','m202-report','output'):
        p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.m189_report,M189_SHA),checked(a.m197_report,M197_SHA),checked(a.m200_report,M200_SHA),checked(a.m202_report,M202_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
