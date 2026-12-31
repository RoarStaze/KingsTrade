"""M70: fixed multi-month support-conditioned value generalization."""
import argparse
from pathlib import Path
from datetime import datetime,timedelta,timezone
from collections import defaultdict
from decimal import Decimal
import json
import math
from king_joint_depth import side_features,supported,fit_binary,probabilities,quality,replay_joint,diagnostic
from king_fresh_depth import fresh_design
from king_checkpoint_replay import validate_evidence
from king_quote_calibration import checked,CEILING

SPECS=[
('Feb_Recipe_Normalized_20260201_20260228','e1b231918489d8907999d8f5e88cc9b3f48fa35f34a69f6201cf28c0217102ba','2026-02-01','2026-03-01',2541,'train'),
('March_Flow_Normalized_20260301_20260331','fc62b1d6bdf529f9a06cf36a53aecaea6129bc9779727d22f8deb23f7ab5905a','2026-03-01','2026-04-01',2881,'train'),
('April_Strike_Tail_Normalized_20260401_20260430','ad96ea80d4c2b31a7b85745e4034f72385237c87ca84138eef261da965362c7e','2026-04-01','2026-05-01',2804,'train'),
('May_Calibration_Normalized_20260501_20260531','fb22ace3a37a8a3b9b5a24bf9491b24522ac1b956a39eb27cead041d1de33def','2026-05-01','2026-06-01',2921,'train'),
('Multiblock_Normalized_20260601_20260630','0ccfc4f629070190925f2c26fe2f5c8f589fbf9d7896e36f8b92909d1b8be57f','2026-06-01','2026-07-01',2824,'train'),
('Horizons_Normalized_20260701_20260720','da042fe37c87478c21a41b1da56b436c429fc7bd3996d35679f875f76fc75fc7','2026-07-01','2026-07-21',1892,'train'),
('July_Replication_Normalized_20260721_20260731','587f9c92b1845f92aeabc521b1e70d2e96d99135c9c117e973a5a9cc8a38d573','2026-07-21','2026-08-01',1030,'train'),
('Joint_Support_Normalized_20260801_20260822','f2b241b1c0cb8bb6606ad9adc2eda1b269ca5d91a7262eab19ea047274d1b3f4','2026-08-01','2026-08-23',2082,'aug1_22'),
('Frozen_Replication_Normalized_20260823_20260830','2726e64d5eb8b5496302218fcc5809dcfc4442321f61ad1f8691cec6939a23f6','2026-08-23','2026-08-31',759,'aug23_30'),
('Sept_Replication_Normalized_20260923_20260930','b8556b4c983b4567130b25de74d715e5e4a909d9df6032e283bd02cc08f4f332','2026-09-23','2026-10-01',759,'sept'),
('Print_Support_Normalized_20261124_20261202','9b934eaca668644fe1a27df9c8a52fdb70866fb08a85d4132780c40d9e5b3b39','2026-11-28','2026-12-03',480,'nov')]
def stamp(s):return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)

def train_eligible(close,receipt):
    return close<stamp('2026-08-01') and receipt<stamp('2026-08-01')-timedelta(minutes=30)

def make_row(item,ev,lo,hi):
    r=item['row'];c,t,s=[datetime.fromisoformat(r[k]) for k in ('close','checkpoint','receipt')]
    if (any(x.tzinfo is None for x in (c,t,s)) or not lo<=c<hi or t!=c-timedelta(seconds=480)
        or not c<s or s.timestamp()>=CEILING or type(r['y']) is not int or r['y'] not in (0,1)
        or not 0<Decimal(r['bid'])<=Decimal(r['ask'])<1):
        raise ValueError('Invalid or protected historical market')
    f=r['full'];base=fresh_design(r,item['stale']);sigma=item['sigma']
    if not math.isfinite(sigma) or sigma<0 or not math.isclose(sigma,f[15],rel_tol=1e-8,abs_tol=1e-12):
        raise ValueError('Incompatible normalized volatility')
    validate_evidence(ev);opts=[]
    for side,last in ev['last'].items():
        o=side_features(base,[0.]*4,f[14],sigma,f[8],f[12],side,float(last))
        if o:opts.append(dict(o,x=o['x'][:8],supported=supported(ev,side,o['price']),won=int((side=='yes')==bool(r['y']))))
    return dict(close=c.timestamp(),receipt=s.timestamp(),at=t.timestamp(),options=opts)

def load_parts(root, *, row_builder=make_row):
    root=Path(root);parts=defaultdict(list);seen=set();closes=set();coverage={}
    for name,sha,lo,hi,count,part in SPECS:
        path=root/('KalshiEdge_BTC_'+name+'.json' if name.startswith('Horizons') else 'KalshiEdge_BTC480_'+name+'.json')
        d=checked(path,sha);rs=[x for v in d['days'].values() for x in v['data']] if 'days' in d else d['data']
        if len(rs)!=count:raise ValueError('Unexpected archive count')
        matched=0
        for item in rs:
            if isinstance(item,list):
                a,b=item
                if any(a['row'][k]!=b['row'][k] for k in ('close','receipt','ticker','y')):raise ValueError('Inconsistent paired record')
                item=a
            r=item['row'];ev=item['evidence'] if 'evidence' in item else d['evidence'][r['ticker']]
            x=row_builder(item,ev,stamp(lo),stamp(hi))
            if r['ticker'] in seen or x['close'] in closes:raise ValueError('Duplicate market across archives')
            seen.add(r['ticker']);closes.add(x['close'])
            if part=='train' and not train_eligible(datetime.fromtimestamp(x['close'],timezone.utc),datetime.fromtimestamp(x['receipt'],timezone.utc)):
                continue
            if x['options']:parts[part].append(x);matched+=1
        coverage[name]=dict(markets=count,matched=matched)
    return parts,coverage

def fit_fixed(rows):
    xs=[];ys=[];weights=[];cx=[];cy=[];cw=[]
    for r in rows:
        valid=[o for o in r['options'] if o['supported']]
        for o in r['options']:
            xs.append(o['x']);ys.append(int(o['supported']));weights.append(1/len(r['options']))
        for o in valid:
            cx.append(o['x']);cy.append(o['won']);cw.append(1/len(valid))
    s=fit_binary(xs,ys,weights);w=fit_binary(cx,cy,cw)
    if s is None or w is None:raise ValueError('Insufficient fit population')
    return (8,s,w)

def run(root):
    parts,coverage=load_parts(root)
    train=sorted(parts['train'],key=lambda r:r['close']);july=[r for r in train if r['close']>=stamp('2026-07-01').timestamp()]
    models={'july_only':fit_fixed(july),'pooled_feb_july':fit_fixed(train)}
    out=dict(scope='Fixed historical multi-month generalization of support-conditioned model on reused target archives; no actual fills, independent holdout or live orders.',
        coverage=coverage,training={'july_only':len(july),'pooled_feb_july':len(train)},quality={},results={},diagnostic={},
        no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for p in ('aug1_22','aug23_30','sept','nov'):
        out['quality'][p]={};out['results'][p]={};out['diagnostic'][p]={}
        for k,m in models.items():
            rr=probabilities(sorted(parts[p],key=lambda r:r['close']),m)
            out['quality'][p][k]=quality(rr);out['results'][p][k]=replay_joint(rr);out['diagnostic'][p][k]=diagnostic(rr)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
