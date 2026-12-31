"""M208: fixed UTC clock forecast comparison on Oct/Nov archived markets."""
import argparse,json,math
from datetime import datetime,timezone
from pathlib import Path
from scipy.special import expit
from king_octnov_usd_forecast import load,align,BLOCKS,SOURCE_SHA
from king_octnov_flow_anchor import attach_flow
from king_market_intercept import fit_intercept
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_clock_regime import clock_features
from king_paired_walkforward import ts
from king_quote_calibration import checked
from king_source_direction import scores
from king_coinflip_diagnostic import paired_bootstrap
M169_SHA='55a43d7c0c9b7a476fe36f40b9d35ecc04b1d1889915928aac8e3cf8d6bd408d'
M171_SHA='2b1747d8df69e92ebbe9ac2b4dd3f0ab5a23c1fba77dd0e604565c8c0ea2f954'
NAMES=('raw','intercept','clock_expanding','clock_frozen')

def features(r):
    z=r['logit']
    if not math.isfinite(z):raise ValueError('Invalid raw market logit')
    return [z,*clock_features(r)]

def describe(rows,ref=None):
    y=[r['yes'] for r in rows];d=[r['day'] for r in rows];p={k:[r[k] for r in rows] for k in NAMES}
    out=dict(count=len(rows),scores={k:scores(y,p[k]) for k in NAMES},
       paired_vs_raw={k:paired_bootstrap(y,p[k],p['raw'],d) for k in NAMES if k!='raw'},
       paired_vs_intercept={k:paired_bootstrap(y,p[k],p['intercept'],d) for k in ('clock_expanding','clock_frozen')})
    if ref is not None:
        for k in ('raw','intercept'):
            if out['scores'][k]!=ref['scores'][k]:raise ValueError('M171 exact score comparator mismatch '+k)
    return out

def run(archive,r169,r171):
    rows=attach_flow(load(archive),archive);matched=align(rows)
    if (len(rows),len(matched))!=(r169['count'],r169['matched']):raise ValueError('M169 source cohort mismatch')
    out=dict(scope='Forecast-only previously examined Oct/Nov dates. Adapted M207 clock mechanism with raw market logit; no side-price or acquisition support data and no P&L evidence.',
             source_sha=SOURCE_SHA,m169_sha=M169_SHA,m171_sha=M171_SHA,coverage={},blocks={},authorizes_orders=False,authorizes_promotion=False)
    allpred=[];frozen=None
    for lo,hi in BLOCKS:
        a,b=ts(lo),ts(hi);tr=[r for r in matched if r['close']<a and r['receipt']<a-1800];ta=[r for r in matched if a<=r['close']<b]
        ref=r169['blocks'][lo]
        if (len(tr),len(ta))!=(ref['train'],ref['target']):raise ValueError('M169 calendar mismatch')
        out['coverage'][lo]=dict(train=len(tr),target=len(ta))
        if 'qualification' in ref:continue
        y=[r['yes'] for r in tr];shift=fit_intercept([r['logit'] for r in tr],y)
        if shift!=r171['blocks'][lo]['shift']:raise ValueError('M171 exact intercept mismatch')
        model=fit_anchor([features(r) for r in tr],y)
        if model is None:raise ValueError('Earlier clock model unavailable')
        if frozen is None:
            frozen=model;out['frozen_training']=dict(first_target=lo,train=len(tr),training_last_receipt=max(r['receipt'] for r in tr))
        pred=[dict(r,intercept=float(expit(r['logit']+shift)),
                  clock_expanding=anchor_predict(features(r),model),clock_frozen=anchor_predict(features(r),frozen)) for r in ta]
        out['blocks'][lo]=describe(pred,r171['blocks'][lo]);allpred.extend(pred)
    out['overall']=describe(allpred,r171['overall'])
    if len(allpred)!=3320:raise ValueError('Unexpected M171 evaluation universe')
    out['months']={str(m):describe([r for r in allpred if datetime.fromtimestamp(r['at'],timezone.utc).month==m]) for m in (10,11)}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive','m169-report','m171-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive,checked(a.m169_report,M169_SHA),checked(a.m171_report,M171_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
