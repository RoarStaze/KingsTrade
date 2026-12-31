"""M170: archived USD + one completed-minute futures-flow forecast ablation."""
import argparse,json,math
from pathlib import Path
from datetime import datetime
from king_octnov_usd_forecast import load,align,BLOCKS,SOURCE_SHA
from king_quote_calibration import checked
from king_paired_walkforward import ts
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_source_direction import scores
from king_coinflip_diagnostic import band,BANDS,paired_bootstrap
PRIOR_SHA='55a43d7c0c9b7a476fe36f40b9d35ecc04b1d1889915928aac8e3cf8d6bd408d'
NAMES=('raw','usd_anchor','flow_anchor','usd_flow')

def features(r,k):
    f=r['flow'];u=r['usd'];p=r['logit']
    if not math.isfinite(f) or not -1<=f<=1:raise ValueError('Invalid completed-minute signed taker imbalance')
    if k=='usd_anchor':return [p,u]
    if k=='flow_anchor':return [p,f]
    if k=='usd_flow':return [p,u,f]
    raise ValueError('Unknown fixed model')

def attach_flow(rows,path):
    d=checked(path,SOURCE_SHA);m={}
    for v in d['data']:
        f=v['futures'];c=datetime.fromisoformat(v['row']['close']).timestamp()
        if len(f)!=23 or not all(math.isfinite(q) for q in f) or not -1<=f[15]<=1 or c in m:raise ValueError('Invalid signed futures source record')
        m[c]=f[15]
    if {r['close'] for r in rows}!=set(m):raise ValueError('Unmatched futures archive')
    return [dict(r,flow=m[r['close']]) for r in rows]

def describe(rows):
    y=[r['yes'] for r in rows];d=[r['day'] for r in rows];p=[r['raw'] for r in rows]
    return dict(count=len(rows),scores={k:scores(y,[r[k] for r in rows]) for k in NAMES},
                paired={k:paired_bootstrap(y,[r[k] for r in rows],p,d) for k in NAMES if k!='raw'},
                paired_vs_usd={k:paired_bootstrap(y,[r[k] for r in rows],[r['usd_anchor'] for r in rows],d) for k in ('flow_anchor','usd_flow')})

def run(path,prior):
    rows=attach_flow(load(path),path);mr=align(rows)
    if (len(rows),len(mr))!=(prior['count'],prior['matched']):raise ValueError('M169 archive coverage mismatch')
    allpred=[];out=dict(scope='Forecast-only archived Oct/Nov futures flow ablation; reused outcomes, no fill evidence.',source_sha=SOURCE_SHA,prior_sha=PRIOR_SHA,count=len(rows),matched=len(mr),blocks={},authorizes_orders=False,authorizes_promotion=False)
    for lo,hi in BLOCKS:
        a,b=ts(lo),ts(hi);tr=[r for r in mr if r['close']<a and r['receipt']<a-1800];ta=[r for r in mr if a<=r['close']<b]
        ref=prior['blocks'][lo]
        if (len(tr),len(ta))!=(ref['train'],ref['target']):raise ValueError('M169 cohort mismatch')
        if 'qualification' in ref:continue
        y=[r['yes'] for r in tr];mods={k:fit_anchor([features(r,k) for r in tr],y) for k in NAMES if k!='raw'}
        if any(v is None for v in mods.values()):raise ValueError('M169 eligible fit unexpectedly unavailable')
        pred=[dict(r,**{k:anchor_predict(features(r,k),m) for k,m in mods.items()}) for r in ta]
        q=describe(pred)
        for k in ('raw','usd_anchor'):
            if q['scores'][k]!=ref['forecast']['scores'][k]:raise ValueError('M169 comparator mismatch')
        out['blocks'][lo]=q;allpred.extend(pred)
        print(lo,{k:v['accuracy'] for k,v in q['scores'].items()},flush=True)
    total=describe(allpred)
    for k in ('raw','usd_anchor'):
        if total['scores'][k]!=prior['overall']['scores'][k]:raise ValueError('M169 overall comparator mismatch')
    out['overall']=total;out['bands']={k:describe([r for r in allpred if band(r['raw'])==k]) for k in BANDS}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
