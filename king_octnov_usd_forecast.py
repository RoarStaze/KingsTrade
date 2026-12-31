"""M169: archived Oct/Nov USD- versus USDT-gap forecast-only validation."""
import argparse,json,math
from pathlib import Path
from datetime import datetime,timedelta
from scipy.special import ndtr
from king_quote_calibration import checked,CEILING
from king_paired_walkforward import ts
from king_fresh_depth import fresh_design
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_gap_bias_diagnostic import evaluation
from king_source_direction import scores
from king_coinflip_diagnostic import band,BANDS,paired_bootstrap
from king_monotone_price import sigmoid
SOURCE_SHA='b96f70ee2247543ba9d5e140f0ff70c69c338c36d8b1a544ea6e19b503e710e0'
BLOCKS=(('2026-10-13','2026-10-20'),('2026-10-20','2026-10-27'),('2026-10-27','2026-11-03'),('2026-11-03','2026-11-10'),('2026-11-10','2026-11-17'),('2026-11-17','2026-11-24'),('2026-11-24','2026-11-28'))
NAMES=('raw','usdt_normal','usd_normal','usdt_anchor','usd_anchor','usd_corrected_anchor','quote_motion')

def normalize(g,sigma):
    if not math.isfinite(g) or not math.isfinite(sigma) or sigma<0:raise ValueError('Invalid structural feature')
    return max(-8.,min(8.,g/(max(sigma,1e-6)*math.sqrt(480))))

def parse(item):
    row=item['row'];c,t,r=[datetime.fromisoformat(row[k]) for k in ('close','checkpoint','receipt')]
    if any(v.tzinfo is None for v in (c,t,r)) or not c-t==timedelta(seconds=480) or not c<r or r.timestamp()>=CEILING:
        raise ValueError('Invalid or protected archive clock')
    close=c.timestamp();at=t.timestamp();receipt=r.timestamp()
    if not (ts('2026-10-01')<=close<ts('2026-10-29') or ts('2026-11-02')<=close<ts('2026-11-28')):
        raise ValueError('Unspecified archive calendar')
    f=row['full'];usd=item['usd'];g=item['gap'];sig=item['sigma'];y=row['y']
    if (len(f)!=28 or len(usd)!=41 or usd[:28]!=f or not math.isclose(g,usd[29],rel_tol=1e-10,abs_tol=1e-12)
        or not math.isclose(g,usd[28]+f[22],rel_tol=1e-10,abs_tol=1e-12)
        or not math.isclose(sig,f[15],rel_tol=1e-10,abs_tol=1e-12)
        or not 0<float(row['bid'])<=float(row['ask'])<1 or type(y) is not int or y not in (0,1)
        or not all(math.isfinite(v) for v in (*usd,sig,g))):raise ValueError('Invalid normalized source identity')
    x=fresh_design(row,item['stale'])
    return dict(close=close,at=at,receipt=receipt,day=int(at//86400)*86400,yes=y,logit=x[0],raw=sigmoid(x[0]),motion=x[1],usdt=normalize(f[14],sig),usd=normalize(g,sig))

def load(path):
    d=checked(path,SOURCE_SHA)
    if d['policy']!='BTC480_PUBLIC_FUTURES_V1' or d['protection_ceiling']!='2026-12-03' or len(d['data'])!=5120:
        raise ValueError('Archive identity mismatch')
    r=[parse(x) for x in d['data']]
    if len({x['close'] for x in r})!=len(r) or len({x['row']['ticker'] for x in d['data']})!=len(r):raise ValueError('Duplicate market')
    return sorted(r,key=lambda z:z['close'])

def align(rows):
    offsets={}
    for k in ('usdt','usd'):
        data=[dict(close=r['close'],day=r['day'],yes=r['yes'],raw_quote=r['raw'],gap=r[k]) for r in rows]
        pred,cov=evaluation(data)
        offsets[k]={r['close']:cov[str(r['day'])]['offset'] for r in pred}
    ids=set(offsets['usdt'])&set(offsets['usd'])
    return [dict(r,usd_corrected=r['usd']-offsets['usd'][r['close']]) for r in rows if r['close'] in ids]

def describe(rows):
    y=[r['yes'] for r in rows];d=[r['day'] for r in rows];raw=[r['raw'] for r in rows]
    return dict(count=len(rows),scores={k:scores(y,[r[k] for r in rows]) for k in NAMES},
                paired={k:paired_bootstrap(y,[r[k] for r in rows],raw,d) for k in NAMES if k!='raw'})

def run(path):
    rows=load(path);mr=align(rows);out=dict(scope='Historical forecast-only archived Oct-Nov USD comparison, labels seen in prior KalshiEdge research, no acquisition support or actual fills.',source_sha=SOURCE_SHA,count=len(rows),matched=len(mr),blocks={},authorizes_orders=False,authorizes_promotion=False)
    allpred=[];map_={'usdt_anchor':'usdt','usd_anchor':'usd','usd_corrected_anchor':'usd_corrected','quote_motion':'motion'}
    for lo,hi in BLOCKS:
        a,b=ts(lo),ts(hi);tr=[r for r in mr if r['close']<a and r['receipt']<a-1800];ta=[r for r in mr if a<=r['close']<b]
        n=sum(a<=r['close']<b for r in rows);nd=len({r['day'] for r in tr});td=len({r['day'] for r in ta})
        block=dict(train=len(tr),train_days=nd,original=n,target=len(ta),target_days=td);out['blocks'][lo]=block
        if len(tr)<1000 or nd<7 or len(ta)<200 or td<4:block['qualification']='INSUFFICIENT_MATCHED_COVERAGE';continue
        y=[r['yes'] for r in tr];models={k:fit_anchor([[r['logit'],r[f]] for r in tr],y) for k,f in map_.items()}
        if any(v is None for v in models.values()):block['qualification']='INSUFFICIENT_EARLIER_LABELS';continue
        pred=[]
        for r in ta:
            q=dict(r,usdt_normal=float(ndtr(r['usdt'])),usd_normal=float(ndtr(r['usd'])))
            q.update({k:anchor_predict([r['logit'],r[f]],models[k]) for k,f in map_.items()});pred.append(q)
        block['forecast']=describe(pred);allpred.extend(pred)
        print(lo,len(pred),{k:v['accuracy'] for k,v in block['forecast']['scores'].items()},flush=True)
    out['overall']=describe(allpred);out['bands']={k:describe([r for r in allpred if band(r['raw'])==k]) for k in BANDS}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
