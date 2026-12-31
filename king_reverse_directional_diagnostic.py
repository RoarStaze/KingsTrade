"""M131: matched raw-market directional diagnostic, without refitting or altering any strategy."""
import argparse,json,math
from pathlib import Path
from statistics import mean
from scipy.special import expit
from king_explicit_micro_compare import load_explicit,load_lighter,load_markets,extend
from king_aug_explicit_compare import (load_august,validate_lighter,extend_august,LIGHTER_FEATURE_SHA,JULY_EXPLICIT_SHA)
from king_paired_walkforward import ts
from king_quote_calibration import checked
M129_SHA='7b75c9e296536beac3577235ea0222da6d26e06d65c17b6befc0db2a6a85963f'

def market_baseline(rows):
    bo=[];ac=[]
    for r in rows:
        if not r['options']:continue
        x=r['options'][0]
        if not math.isfinite(x['x'][0]) or type(x['won']) is not int or x['won'] not in (0,1):raise ValueError('Invalid market observation')
        p=float(expit(x['x'][0]));bo.append((p-x['won'])**2);ac.append(int((p>=.5)==bool(x['won'])))
    return dict(markets=len(bo),accuracy=mean(ac) if ac else None,brier=mean(bo) if bo else None)

def run(root,july_manifest,july_lighter,aug_lighter,report):
    j_exp,_=load_explicit(july_manifest,JULY_EXPLICIT_SHA);j_light=load_lighter(july_lighter);j_orig,j_ev=load_markets(root)
    j_match=[r for r in j_orig if r[1]['close'] in j_exp and r[1]['close'] in j_light]
    a_light=validate_lighter(checked(aug_lighter,LIGHTER_FEATURE_SHA));a_orig,a_ev=load_august(root)
    a_match=[r for r in a_orig if r['close'] in a_light]
    ref=checked(report,M129_SHA)
    out={'scope':'Matched directional diagnostic only; no actual profitability, strategy change or promotion','M129_report_sha':M129_SHA,'cohorts':{}}
    for tag,rows,ev,ext,close,tag2 in [('july',j_match,j_ev,extend,lambda p:p[1]['close'],'explicit'),('august',a_match,a_ev,extend_august,lambda r:r['close'],'external')]:
        out['cohorts'][tag]={}
        for kind,b in ref['results'][tag].items():
            ds={ts(day) for day,r in b['coverage'].items() if r['qualified']}
            target=[r for r in rows if int(close(r)//86400)*86400 in ds]
            scored=[ext(r,ev,None,kind) for r in target]
            x=market_baseline(scored);n=x.pop('markets')
            if n!=b['results']['base']['unconditional']['markets'] or n!=b['results'][tag2]['unconditional']['markets']:raise ValueError('Unmatched directional cohort')
            out['cohorts'][tag][kind]=dict(markets=n,fresh=x,reverse_common=b['results']['base']['unconditional'],reverse_source=b['results'][tag2]['unconditional'])
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','july-source-grid-manifest','july-lighter-features','august-lighter-features','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,a.july_source_grid_manifest,a.july_lighter_features,a.august_lighter_features,a.prior_report)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
