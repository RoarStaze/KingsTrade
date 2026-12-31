"""M181: earlier-only ETH quote one-feature market-prior ablation."""
import argparse,json,math
from pathlib import Path
from datetime import datetime,timedelta
from scipy.special import expit
from king_pooled_joint import SPECS
from king_monotone_price import load,sigmoid
from king_quote_calibration import checked
from king_paired_walkforward import ts
from king_reverse_factorization import market_example,market_inputs,fit_reverse,decode,summarize
from king_common_dynamics import fit,paired
from king_joint_depth import probabilities,predict_binary
from king_debit_cap import FEE,resized
from king_aug_micro_context import count_days,eligible_single
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_market_intercept import fit_intercept
from king_source_direction import scores
from king_coinflip_diagnostic import paired_bootstrap
SOURCE_SHA='c59bb38dadaa71ccde7e70706a131bd0227c7790b78029a1b72607336341ce93'
TOKENS=('May_Calibration','Multiblock','Horizons','July_Replication')
BLOCKS=(('2026-05-15','2026-06-01'),('2026-06-01','2026-07-01'),('2026-07-01','2026-08-01'))
NAMES=('base','raw','intercept','eth_logit','eth_diff')

def eth_values(v,p,stale):
    if len(v)!=7 or not all(math.isfinite(z) for z in v):raise ValueError('Invalid ETH quote vector')
    q=v[6]+p
    if not 0<q<1 or not math.isclose(q-stale,v[5],rel_tol=1e-10,abs_tol=1e-12) or not math.isclose(sigmoid(v[0]),max(.001,min(.999,q)),rel_tol=1e-10,abs_tol=1e-12):
        raise ValueError('Inconsistent prior ETH quote identity')
    return dict(eth_logit=v[0],eth_diff=v[6])

def source(root,archive):
    d=checked(archive,SOURCE_SHA);expected={};rows={}
    for name,sha,lo,hi,count,_ in SPECS:
        if not any(name.startswith(k) for k in TOKENS):continue
        file='KalshiEdge_BTC_'+name+'.json' if name.startswith('Horizons') else 'KalshiEdge_BTC480_'+name+'.json'
        expected[file]=sha;j=checked(root/file,sha);raw=[x for z in j['days'].values() for x in z['data']]
        if len(raw)!=count:raise ValueError('BTC source calendar mismatch')
        for r in raw:
            if isinstance(r,list):r=r[0]
            t=r['row'];c=datetime.fromisoformat(t['close']);a=datetime.fromisoformat(t['checkpoint'])
            if not ts(lo)<=c.timestamp()<ts(hi) or c-a!=timedelta(seconds=480) or t['ticker'] in rows:raise ValueError('BTC identity/clock mismatch')
            rows[t['ticker']]=(c.timestamp(),c.date().isoformat(),t['p'],r['stale'])
    if d['source_digests']!=expected or len(rows)!=8667 or len(d['days'])!=92:raise ValueError('ETH exact source coverage mismatch')
    src={};seen=set()
    for day,q in sorted(d['days'].items()):
        inputs=sorted(k for k,v in rows.items() if v[1]==day)
        if q['policy']!='BTC480_ETH_CROSS_MARKET_V1' or q['day']!=day or q['inputs']!=inputs or set(q['values'])!=set(inputs) or q['counts'].get('matched')!=len(inputs):raise ValueError('ETH prior-day coverage mismatch')
        for ticker,v in q['values'].items():
            c,_,p,stale=rows[ticker]
            if c in src or ticker in seen:raise ValueError('Duplicate ETH match')
            src[c]=eth_values(v,p,stale);seen.add(ticker)
    if len(src)!=len(rows):raise ValueError('Unmatched ETH vectors')
    return src,expected

def predict(rows,src,b0,mods,w,l):
    out={k:[] for k in NAMES if k!='base'};fc=[]
    for r in rows:
        x=market_inputs(r,8);opts={k:[] for k in out}
        if x is not None:
            q=dict(raw=sigmoid(x[0]),intercept=float(expit(x[0]+b0)));q.update({k:anchor_predict([x[0],src[r['close']][k]],m) for k,m in mods.items()})
            fc.append(dict(close=r['close'],yes=market_example(r,8)[1],**q))
            st=[(o,predict_binary(w,o['x'][:8]),predict_binary(l,o['x'][:8])) for o in r['options']]
            for k,p in q.items():
                for o,sw,sl in st:
                    z=p if o['side']=='yes' else 1-p;s,u=decode(z,sw,sl);opts[k].append(dict(o,s=s,p=u))
        for k in out:out[k].append(dict(r,options=opts[k]))
    return out,fc

def describe(pred,fc):
    y=[r['yes'] for r in fc];d=[r['close']//86400 for r in fc];p=[r['intercept'] for r in fc]
    return dict(results={k:summarize(v) for k,v in pred.items()},accuracy={k:scores(y,[r[k] for r in fc]) for k in NAMES if k!='base'},
                paired_forecast={k:paired_bootstrap(y,[r[k] for r in fc],p,d) for k in ('raw','eth_logit','eth_diff')},
                paired_value={k:paired(pred['intercept'],v) for k,v in pred.items() if k!='intercept'})

def run(root,archive):
    src,sc=source(root,archive);rows,ev,cov=load(root)
    matched=[p for p in rows if p['close'] in src]
    if len(matched)!=sum(cov[k.removeprefix('KalshiEdge_BTC480_').removeprefix('KalshiEdge_BTC_').removesuffix('.json')]['matched'] for k in sc):raise ValueError('BTC print support matched coverage mismatch')
    out=dict(scope='Stored strictly prior ETH quote proxy historical print support comparison, reused outcomes, no actual fills or promotion.',source_sha=SOURCE_SHA,source_digests=sc,matched=len(matched),blocks={},continuous={},authorizes_orders=False,authorizes_promotion=False,no_trade=dict(trades=0,pnl=0.))
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in matched];allpred={k:[] for k in NAMES};fc=[]
        for lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b]
            n=sum(bool(p['options']) for p in ta);nd=count_days([p for p in ta if p['options']])
            block=dict(train=len(tr),train_days=count_days(tr),target=len(ta),feasible=n,target_days=nd);out['blocks'].setdefault(lo,{})[fee]=block
            if len(tr)<1000 or count_days(tr)<7 or n<200 or nd<4:block['qualification']='INSUFFICIENT_MATCHED_COVERAGE';continue
            x,y=zip(*(market_example(p,8) for p in tr));b0=fit_intercept([z[0] for z in x],y);m=fit_reverse(tr,8)
            mods={k:fit_anchor([[z[0],src[p['close']][k]] for p,z in zip(tr,x)],y) for k in ('eth_logit','eth_diff')}
            if m is None or any(v is None for v in mods.values()):block['qualification']='INSUFFICIENT_EARLIER_LABELS';continue
            _,_,w,l=m;pred,f=predict(ta,src,b0,mods,w,l);pred['base']=probabilities(ta,fit(tr,8))
            block.update(describe(pred,f));fc.extend(f)
            for k in NAMES:allpred[k].extend(pred[k])
            print(lo,fee,{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl'],block['accuracy'].get(k,{}).get('accuracy')) for k,v in block['results'].items()},flush=True)
        if fc:out['continuous'][fee]=describe(allpred,fc)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','eth-archive','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,a.eth_archive)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
