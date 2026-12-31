"""M64: replicate an exact frozen earlier-calendar depth model; no later fitting."""
import argparse
import json
from pathlib import Path
import numpy as np
from king_depth_context import (REPLICATION_BLOCKS,EARLIER_BLOCKS,stamp,load_books,book_feature,
    positive_diagnostic,paired_brier,run as refit)
from king_quote_calibration import checked,ROWS_SHA,QUOTES_SHA,CEILING,market_windows,predicted,replay,quality

def frozen_models(report,reproduced):
    if report!=reproduced or report.get('qualification') is not None:
        raise ValueError('Frozen earlier report not exactly reproduced')
    models=report.get('models',{})
    if set(models)!={'market','path','book_pressure'} or models['market'] is not None:
        raise ValueError('Invalid frozen model names')
    out={'market':None}
    for k,n in [('path',4),('book_pressure',8)]:
        try:b,scale=(np.asarray(v,dtype=float) for v in models[k])
        except (TypeError,ValueError):raise ValueError('Invalid frozen coefficients')
        if b.shape!=(n,) or scale.shape!=(n,) or not np.isfinite(b).all() or not np.isfinite(scale).all() or not (scale>0).all():
            raise ValueError('Invalid frozen coefficients or scale')
        out[k]=(b,scale)
    return out

def run(rows_path,quotes_path,prior_manifest,prior_manifest_sha,prior_report,prior_report_sha,manifest,manifest_sha):
    # Verify earlier exact fit and historical diagnostics before touching replication input.
    prior=checked(prior_report,prior_report_sha)
    models=frozen_models(prior,refit(rows_path,quotes_path,prior_manifest,prior_manifest_sha,EARLIER_BLOCKS))
    ix=load_books(manifest,manifest_sha,REPLICATION_BLOCKS)
    rows=checked(rows_path,ROWS_SHA);quotes=checked(quotes_path,QUOTES_SHA)
    if len(rows)!=6499 or len(quotes)!=6499 or len({r['ticker'] for r in rows})!=6499 or set(quotes)!={r['ticker'] for r in rows}:
        raise ValueError('Unexpected matched market universe')
    lo,hi=(stamp(s).timestamp() for s in REPLICATION_BLOCKS[0])
    rs=[];original=0
    for r in sorted(rows,key=lambda r:r['observed']):
        c=r['observed']+480;s=r['settled']
        if not c<=s<CEILING:raise ValueError('Protected or invalid market time')
        if not lo<=c<hi:continue
        x=market_windows(r,quotes[r['ticker']]);original+=len(x['obs']);new=[]
        for o in x['obs']:
            f=book_feature(ix,o['at'])
            if f is not None:new.append(dict(o,x=o['x']+f))
        x['obs']=new;rs.append(x)
    coverage=dict(markets=len(rs),matched=sum(bool(r['obs']) for r in rs),windows=sum(len(r['obs']) for r in rs),
                  original_windows=original,matched_days=len({r['close']//86400 for r in rs if r['obs']}))
    out=dict(scope='Frozen previously studied historical archive, new source covariates only; no independent holdout, actual orders or fills.',
             coverage=coverage,source_snapshots=len(ix[0]),manifest_sha256=manifest_sha,frozen_report_sha256=prior_report_sha,
             no_trade=dict(trades=0,pnl=0.),authorizes_orders=False,authorizes_promotion=False)
    if coverage['matched']<500 or coverage['matched_days']<7:return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE')
    out['quality']={k:quality(rs,v) for k,v in models.items()}
    out['results']={k:{f'{r}:{s}':replay(rs,lambda o,m=v:predicted(o,m),r,s)
                       for r in (.01,.03) for s in ('best','worst')} for k,v in models.items()}
    out['paired_brier']=paired_brier(rs,lambda o:predicted(o,models['path']),lambda o:predicted(o,models['book_pressure']))
    out['positive_edge_diagnostic']={k:positive_diagnostic(rs,lambda o,m=v:predicted(o,m)) for k,v in models.items()}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('rows','quotes','prior-manifest','prior-report','manifest','output'):p.add_argument('--'+name,required=True,type=Path)
    for name in ('prior-manifest','prior-report','manifest'):p.add_argument('--'+name+'-sha256',required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    result=run(a.rows,a.quotes,a.prior_manifest,a.prior_manifest_sha256,a.prior_report,a.prior_report_sha256,a.manifest,a.manifest_sha256)
    with out.open('x') as f:json.dump(result,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
