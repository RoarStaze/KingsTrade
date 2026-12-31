"""M207: fixed predecision UTC calendar regime forecast diagnostic."""
import argparse,json,math
from datetime import datetime,timezone
from pathlib import Path
from king_broad_coherent import (load,BLOCKS,design,make_forecast,forecast_summary,
    market_inputs,market_example,fit_anchor,anchor_predict,fit_reverse,decode,summarize,
    predict_binary,errors,paired_dollars,eligible_single,count_days,ts,FEE,resized,
    replay,checked,PRIOR_SHA,M138_SHA,NAMES)
from king_source_direction import scores
from king_coinflip_diagnostic import paired_bootstrap
M205_SHA='30768dcafcf3b808d4146701b1620d292bd19ff2fb5ba3cdac95a5ee91be94e8'
ALL=(*NAMES,'clock_offset')

def clock_features(row):
    t=row['at']
    if not math.isfinite(t) or row['close']-t!=480:raise ValueError('Invalid 480s decision clock')
    phase=2*math.pi*(t%86400)/86400
    return [math.sin(phase),math.cos(phase),float(datetime.fromtimestamp(t,timezone.utc).weekday()>=5)]

def design_clock(row):
    return [*design(row),*clock_features(row)]

def forecast(train,target):
    base=make_forecast(train,target)
    m=fit_anchor([design_clock(r) for r in train],[market_example(r,8)[1] for r in train])
    if m is None:raise ValueError('Earlier clock forecast unavailable')
    for r in target:base[r['close']]['clock_offset']=anchor_predict(design_clock(r),m)
    return base

def describe(fc,ref):
    raw=forecast_summary(fc)
    if raw!=ref:raise ValueError('M205 exact unconditional control mismatch')
    y=[v['yes'] for v in fc.values()];d=[int(t//86400) for t in fc]
    q=[v['clock_offset'] for v in fc.values()]
    return dict(controls=raw,clock=scores(y,q),
        paired_vs_coherent=paired_bootstrap(y,q,[v['coherent_offset'] for v in fc.values()],d),
        paired_vs_fresh=paired_bootstrap(y,q,[v['fresh_raw'] for v in fc.values()],d))

def project(rows,fc,model):
    n,_,w,l=model;pred={k:[] for k in ALL}
    for r in rows:
        x=market_inputs(r,n);opts={k:[] for k in ALL}
        if x is not None:
            f=fc[r['close']]
            for o in r['options']:
                sw=predict_binary(w,o['x'][:n]);sl=predict_binary(l,o['x'][:n])
                for k in ALL:
                    p=f[k] if o['side']=='yes' else 1-f[k]
                    s,c=decode(p,sw,sl)
                    opts[k].append(dict(o,s=s,p=c,unconditional=p))
        for k in ALL:pred[k].append(dict(r,options=opts[k]))
    return pred

def value(pred,ref):
    for k in NAMES:
        if json.loads(json.dumps(replay(pred[k])))!=ref['results'][k]['replay']:raise ValueError('M205 exact replay mismatch '+k)
    return dict(results={k:summarize(v) for k,v in pred.items()},
                dollar_errors={k:errors(v) for k,v in pred.items()},
                paired_dollar_vs_coherent=paired_dollars(pred['coherent_offset'],pred['clock_offset']))

def run(root,ref205):
    rows,ev,cov=load(root)
    if cov!=ref205['archive_coverage']:raise ValueError('M205 archive mismatch')
    out=dict(scope='Reused earlier-only historical UTC calendar regime ablation, no independent evidence or actual fills.',m205_sha=M205_SHA,
        m137_sha=PRIOR_SHA,m138_sha=M138_SHA,archive_coverage=cov,forecast={},blocks={},continuous={},authorizes_orders=False,authorizes_promotion=False)
    allfc={};forecasts={}
    for tag,lo,hi in BLOCKS:
        if tag not in ref205['forecast']:continue
        a,b=ts(lo),ts(hi);tr=[r for r in rows if eligible_single(r,a)];ta=[r for r in rows if a<=r['close']<b]
        ref=ref205['forecast'][tag]
        if len(tr)!=ref['train'] or len(ta)!=ref['target']:raise ValueError('M205 original cohort mismatch')
        f=forecast(tr,ta);forecasts[tag]=f
        if set(f)&set(allfc):raise ValueError('Overlapping target blocks')
        allfc.update(f);out['forecast'][tag]=describe(f,{k:ref[k] for k in ('scores','paired')})
    if len(allfc)!=18430:raise ValueError('Unexpected target universe')
    out['forecast']['continuous']=describe(allfc,ref205['forecast']['continuous'])
    for fee in FEE:
        rr=[resized(r,ev[r['close']],fee) for r in rows];allpred={k:[] for k in ALL}
        for tag,lo,hi in BLOCKS:
            if tag not in forecasts:continue
            a,b=ts(lo),ts(hi);tr=[r for r in rr if r['options'] and eligible_single(r,a)];ta=[r for r in rr if a<=r['close']<b]
            ref=ref205['blocks'][tag][fee]
            if len(tr)!=ref['train'] or len(ta)!=ref['target']:raise ValueError('M205 resized cohort mismatch')
            m=fit_reverse(tr,8)
            if m is None:raise ValueError('Missing original support fit')
            pred=project(ta,forecasts[tag],m);out['blocks'].setdefault(tag,{})[fee]=value(pred,ref)
            for k in ALL:allpred[k].extend(pred[k])
            print(tag,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in out['blocks'][tag][fee]['results'].items()},flush=True)
        out['continuous'][fee]=value(allpred,ref205['continuous'][fee])
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','m205-report','output'):
        p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.m205_report,M205_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
