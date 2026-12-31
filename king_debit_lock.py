"""M93: private immutable paper-research lock; no collection or order path."""
import argparse,hashlib,json,math
from pathlib import Path
import numpy as np
from scipy.special import expit
from king_debit_cap import run as prior,resized
from king_paired_joint import parse
from king_paired_walkforward import eligible,days,ts
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_paired_calibration import positive_supported,correction
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities
from king_adverse_value import predict_binary

PRIOR_SHA='c06c341395edd6da2fc0b139358226ea679c7cb1d05ea7a365473b0861e24984'
START='2027-01-25';END='2027-01-30';SCORE='2027-02-01'
FILES=('king_debit_cap.py','king_size_aware.py','king_corrected_size.py','king_paired_calibration.py','king_paired_joint.py','king_joint_depth.py','king_pooled_joint.py','king_adverse_value.py','king_checkpoint_replay.py','king_fresh_depth.py','king_paired_depth.py','paper.py')

def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def validate_calendar(start,end,score):
    if not ts('2027-01-25')<=ts(start)<ts(end) or ts(end)-ts(start)!=5*86400 or ts(score)<ts(end)+2*86400:raise ValueError('Invalid, protected or premature evaluation calendar')

def pack_binary(m):
    if isinstance(m,float):
        if not math.isfinite(m) or not 0<=m<=1:raise ValueError('Invalid constant')
        return dict(kind='constant',value=m)
    s=m.named_steps['standardscaler'];l=m.named_steps['logisticregression']
    if list(l.classes_)!=[0,1] or l.coef_.shape!=(1,8) or len(s.scale_)!=8:raise ValueError('Invalid binary model')
    return dict(kind='logistic',mean=s.mean_.tolist(),scale=s.scale_.tolist(),coef=l.coef_[0].tolist(),intercept=float(l.intercept_[0]))

def predict_packed(m,x):
    if len(x)!=8 or not all(math.isfinite(v) for v in x):raise ValueError('Invalid feature vector')
    if m['kind']=='constant':
        p=m['value']
        if not math.isfinite(p) or not 0<=p<=1:raise ValueError('Invalid constant')
        return p
    if m['kind']!='logistic':raise ValueError('Invalid packed model')
    means,scales,coef=(np.asarray(m[k],dtype=float) for k in ('mean','scale','coef'))
    if any(v.shape!=(8,) or not np.isfinite(v).all() for v in (means,scales,coef)) or np.any(scales<=0) or not math.isfinite(m['intercept']):raise ValueError('Invalid packed parameters')
    return float(expit(np.dot((np.asarray(x)-means)/scales,coef)+m['intercept']))

def lock(root,prior_report):
    validate_calendar(START,END,SCORE)
    if hashlib.sha256(prior_report.read_bytes()).hexdigest()!=PRIOR_SHA:raise ValueError('Prior report digest mismatch')
    ref=json.loads(prior_report.read_text())
    if json.loads(json.dumps(prior(root)))!=ref:raise ValueError('Original candidate report reproduction mismatch')
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    ev={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    pairs=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    a,b=ts('2026-07-08'),ts('2026-07-12');train=[x for x in pairs if eligible(x,a)];cal=[x for x in pairs if a<=x[0]['close']<b and eligible(x,b)]
    if (len(train),len(cal),days(train),days(cal))!=(660,373,7,4):raise ValueError('Original fit/calendar mismatch')
    out=dict(version='KING240_DEBIT10_V1',source_sha256=SOURCE_SHA,original_report_sha256=PRIOR_SHA,
             fit_close_before='2026-07-08',calibration_close_before='2026-07-12',receipt_embargo_seconds=1800,horizon_seconds=240,
             evaluation=dict(close_start_inclusive=START,close_end_exclusive=END,score_not_before=SCORE,
                min_matched_markets=450,min_days=5,min_supported=30,require_source_authorization=True,
                primary='centicent:corrected',comparison=['centicent:baseline','cent:baseline','cent:corrected_if_qualified','no_trade'],
                require_net_positive=True,report_drawdown=True,report_day_uncertainty=True,report_fee_sensitivity=True,
                authorizes_orders=False,authorizes_promotion=False),
             policy=dict(cap_dollars='0.10',quantity_grid='0.01',quantity_max=10,joint_margin=.05,conditional_margin=.05,bankroll_cap=.02,kelly_fraction=.25,price_reserve=.01,no_retry=True,hold_to_receipt=True),
             code_sha256={name:hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest() for name in FILES},routes={},authorizes_orders=False,authorizes_promotion=False)
    for kind in ('cent','centicent'):
        tr=[resized(x[1],ev[x[1]['close']],kind) for x in train];tr=[x for x in tr if x['options']]
        ca=[resized(x[1],ev[x[1]['close']],kind) for x in cal]
        _,s,w=fit_fixed(tr);m=(8,s,w);cal_scored=probabilities(ca,m);pos=positive_supported(cal_scored);shift=correction(pos)
        old=ref['calendars']['original'][kind]
        if shift!=old['intercept'] or len(tr)!=old['fit'] or len(pos)!=old['cal_positive_supported']:raise ValueError('Earlier calibration mismatch')
        packed=dict(support=pack_binary(s),conditional=pack_binary(w))
        for r in tr+ca:
            for o in r['options']:
                for key,original_model in (('support',s),('conditional',w)):
                    if abs(predict_packed(packed[key],o['x'])-predict_binary(original_model,o['x']))>1e-12:raise ValueError('Packed model parity failed')
        out['routes'][kind]=dict(models=packed,correction=shift,cal_positive_supported=len(pos),fit_markets=len(tr),calibration_markets=len(ca),
                                 calibration_prediction_sha256=digest([[r['close'],[[o['side'],round(o['p'],12),round(o['s'],12)] for o in r['options']]] for r in cal_scored]))
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive-root','prior-report','output'):p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use new private external lock path')
    report=lock(a.archive_root,a.prior_report)
    with out.open('x') as f:f.write(canonical(report))
    print('Private lock SHA256',hashlib.sha256(out.read_bytes()).hexdigest())
if __name__=='__main__':main()
