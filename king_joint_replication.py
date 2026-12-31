"""M69: frozen acquisition-conditioned baseline, later supported-print archive."""
import argparse
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import json
from pathlib import Path
import numpy as np
from king_joint_depth import evaluate,side_features,supported,probabilities,quality,replay_joint,diagnostic
from king_fresh_depth import fresh_design
from king_checkpoint_replay import validate_evidence
from king_quote_calibration import checked,CEILING

NOV_SHA='9b934eaca668644fe1a27df9c8a52fdb70866fb08a85d4132780c40d9e5b3b39'
START=datetime(2026,11,28,tzinfo=timezone.utc)
END=datetime(2026,12,3,tzinfo=timezone.utc)

def verify_prior(report,reproduced,models):
    if report!=json.loads(json.dumps(reproduced,allow_nan=False)) or report.get('qualification') is not None:
        raise ValueError('Frozen earlier results did not reproduce')
    if 'print_reference' not in models or models['print_reference'][0]!=8:
        raise ValueError('Unexpected frozen reference model')
    return models['print_reference']

def validate_time(close,checkpoint,receipt):
    if (any(x.tzinfo is None for x in (close,checkpoint,receipt)) or not START<=close<END
        or close-checkpoint!=timedelta(seconds=480) or not close<receipt or receipt.timestamp()>=CEILING):
        raise ValueError('Protected or invalid replication time')

def replication_features(base,gap,sigma,vol,age,side,last):
    # The frozen simpler model has no external-depth inputs or dependency.
    o=side_features(base,[0.]*4,gap,sigma,vol,age,side,last)
    return None if o is None else dict(o,x=o['x'][:8])

def load_replication(path):
    obj=checked(path,NOV_SHA)
    if obj['policy']!='BTC480_PUBLIC_PRINT_SUPPORT_V1' or len(obj['data'])!=480:
        raise ValueError('Unexpected November replication cache')
    rows=[];seen=set();closes=set()
    for item in obj['data']:
        r=item['row'];c,t,s=(datetime.fromisoformat(r[k]) for k in ('close','checkpoint','receipt'))
        validate_time(c,t,s)
        if (r['ticker'] in seen or c in closes or type(r['y']) is not int or r['y'] not in (0,1)
            or not 0<Decimal(r['bid'])<=Decimal(r['ask'])<1):
            raise ValueError('Invalid or duplicate replication row')
        seen.add(r['ticker']);closes.add(c)
        ev=obj['evidence'][r['ticker']];validate_evidence(ev);base=fresh_design(r,item['stale'])
        f=r['full'];opts=[]
        for side,last in ev['last'].items():
            o=replication_features(base,item['gap'],item['sigma'],f[8],f[12],side,float(last))
            if o is not None:
                opts.append(dict(o,supported=supported(ev,side,o['price']),won=int((side=='yes')==bool(r['y']))))
        if opts:rows.append(dict(close=c.timestamp(),receipt=s.timestamp(),at=t.timestamp(),options=opts))
    return sorted(rows,key=lambda r:r['close'])

def day_uncertainty(result):
    v=np.asarray([result['daily_net'].get(int((START+timedelta(days=i)).timestamp()//86400),0.)
                  for i in range((END-START).days)])
    rng=np.random.default_rng(69);q=v[rng.integers(0,len(v),size=(4000,len(v)))].sum(axis=1)
    return dict(days=len(v),total=float(v.sum()),bootstrap_total_95=[float(x) for x in np.quantile(q,[.025,.975])],
                limitation='Exploratory day-block bootstrap; few historical days, not a reliable profit guarantee.')

def run(first,later,manifest,manifest_sha,prior_report,prior_sha,replication):
    prior=checked(prior_report,prior_sha)
    reproduced=evaluate(first,later,manifest,manifest_sha,freeze=True)
    if not isinstance(reproduced,tuple):raise ValueError('Earlier coverage did not qualify')
    report,models=reproduced;model=verify_prior(prior,report,models)
    # Replication source is opened only after exact prior reconstruction.
    rows=load_replication(replication)
    coverage=dict(markets=480,matched=len(rows),matched_days=len({int(r['close']//86400) for r in rows}),
        available_sides=sum(len(r['options']) for r in rows),supported_sides=sum(o['supported'] for r in rows for o in r['options']))
    out=dict(scope='Frozen print-reference joint acquisition/value model on previously studied later public-print archive. No new independent outcomes, actual fills or live orders.',
        coverage=coverage,frozen_report_sha256=prior_sha,no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    if coverage['matched']<400 or coverage['matched_days']<5:return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    rr=probabilities(rows,model);result=replay_joint(rr)
    out.update(quality=quality(rr),result=result,uncertainty=day_uncertainty(result),positive_joint_diagnostic=diagnostic(rr))
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('first','later','manifest','prior-report','replication','output'):p.add_argument('--'+name,required=True,type=Path)
    for name in ('manifest','prior-report'):p.add_argument('--'+name+'-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.first,a.later,a.manifest,a.manifest_sha256,a.prior_report,a.prior_report_sha256,a.replication)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
