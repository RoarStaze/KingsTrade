"""M98: fixed multi-horizon transfer research on earlier private print archives."""
import argparse,json,math
from pathlib import Path
from collections import defaultdict
from king_pooled_joint import SPECS,stamp,make_row,fit_fixed
from king_paired_joint import parse
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_paired_walkforward import eligible,days,ts
from king_paired_calendar import ALT_FIT,ALT_CAL,ALT_BLOCKS
from king_debit_cap import resized,replay
from king_paired_calibration import positive_supported,correction,adjusted
from king_joint_depth import probabilities,quality,diagnostic
from king_common_dynamics import paired

def aux_eligible(r):
    c=ts('2026-07-01')
    return r['close']<c and r['receipt']<c-1800

def add_horizon(r,h):
    if h not in (240,480):raise ValueError('Unsupported horizon')
    v=float(h==480);opts=[]
    for o in r['options']:
        x=o['x']
        if len(x)!=8 or not all(math.isfinite(z) for z in x):raise ValueError('Invalid shared inputs')
        opts.append(dict(o,x=list(x)+[v,v*x[0],v*x[5]]))
    return dict(r,options=opts)

def auxiliary(root):
    out=[];seen=set();closes=set();coverage={}
    for name,sha,lo,hi,count,part in SPECS[:5]:
        if part!='train' or ts(hi)>ts('2026-07-01'):raise ValueError('Unexpected earlier archive')
        d=checked(root/('KalshiEdge_BTC480_'+name+'.json'),sha)
        rs=[x for v in d['days'].values() for x in v['data']] if 'days' in d else d['data']
        if len(rs)!=count:raise ValueError('Unexpected archive count')
        n=0
        for item in rs:
            ticker=item['row']['ticker'];ev=item['evidence'] if 'evidence' in item else d['evidence'][ticker]
            r=make_row(item,ev,stamp(lo),stamp(hi))
            if ticker in seen or r['close'] in closes:raise ValueError('Duplicate auxiliary market')
            seen.add(ticker);closes.add(r['close'])
            if not aux_eligible(r):continue
            r=resized(r,ev,'centicent')
            if r['options']:out.append(add_horizon(r,480));n+=1
        coverage[name]=dict(original=count,matched=n)
    return out,coverage

def weighted_examples(aux,target,conditional):
    groups=[]
    for rows in (aux,target):
        valid=[([o for o in r['options'] if not conditional or o['supported']]) for r in rows]
        groups.append([v for v in valid if v])
    if not all(groups):raise ValueError('Insufficient matched horizon population')
    mass=len(groups[1])/2
    x=[];y=[];w=[]
    for rows in groups:
        for opts in rows:
            for o in opts:
                x.append(o['x']);y.append(o['won'] if conditional else int(o['supported']))
                w.append(mass/(len(rows)*len(opts)))
    return x,y,w

def fit_transfer(aux,target):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    def fit_one(cond):
        x,y,w=weighted_examples(aux,target,cond)
        if len(y)<40 or min(sum(y),len(y)-sum(y))<10:raise ValueError('Insufficient transfer classes')
        m=make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=1000))
        return m.fit(x,y,standardscaler__sample_weight=w,logisticregression__sample_weight=w)
    return (11,fit_one(False),fit_one(True))

def run(root):
    aux,cov=auxiliary(root)
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    if {r['close'] for r in aux}&{x[1]['close'] for x in orig}:raise ValueError('Auxiliary-target overlap')
    out=dict(scope='Fixed earlier multi-horizon transfer on reused 240-second historical print supports, no actual fills, independent holdout or orders.',auxiliary=len(aux),source_coverage=cov,calendars={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for name,fit_cut,cal_cut,blocks in (('original','2026-07-08','2026-07-12',(('2026-07-12','2026-07-16'),('2026-07-16','2026-07-21'))),('alternate',ALT_FIT,ALT_CAL,ALT_BLOCKS)):
        a,b=ts(fit_cut),ts(cal_cut);train=[x for x in orig if eligible(x,a)];cal=[x for x in orig if a<=x[0]['close']<b and eligible(x,b)]
        if len(train)<500 or days(train)<7 or len(cal)<200 or days(cal)<4 or len(aux)<500:raise ValueError('Insufficient earlier calendar')
        tr=[resized(x[1],ev[x[1]['close']],'centicent') for x in train];tr=[x for x in tr if x['options']]
        ca=[resized(x[1],ev[x[1]['close']],'centicent') for x in cal]
        base=fit_fixed(tr);transfer=fit_transfer(aux,[add_horizon(x,240) for x in tr])
        mods={'base':base,'transfer':transfer};data=lambda rows,k:rows if k=='base' else [add_horizon(r,240) for r in rows]
        shifts={k:correction(positive_supported(probabilities(data(ca,k),m))) for k,m in mods.items()}
        v=dict(fit=len(tr),calibration=len(ca),intercepts=shifts,blocks={});out['calendars'][name]=v
        for lo,hi in blocks:
            target=[resized(x[1],ev[x[1]['close']],'centicent') for x in orig if ts(lo)<=x[0]['close']<ts(hi)]
            pred={k:probabilities(data(target,k),m) for k,m in mods.items()}
            for k,s in shifts.items():
                if s is not None:pred[k+'_corrected']=adjusted(pred[k],s)
            v['blocks'][lo]=dict(results={k:replay(r) for k,r in pred.items()},quality={k:quality(r) for k,r in pred.items()},diagnostic={k:diagnostic(r) for k,r in pred.items()},paired=paired(pred['base'],pred['transfer']))
            print(name,lo,shifts,{k:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected')} for k,v in v['blocks'][lo]['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external report path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
