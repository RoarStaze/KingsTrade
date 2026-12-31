"""M84: alternate fixed calendar stress of the M83 calibration recipe."""
import argparse,hashlib,json
from pathlib import Path
from king_paired_calibration import run as previous,run_calendar
PRIOR_SHA='3ffd599a2059bc419df7d21d22d779af1b733c764048581afc0b45feb5b7505f'
ALT_FIT='2026-07-09'
ALT_CAL='2026-07-13'
ALT_BLOCKS=(('2026-07-13','2026-07-17'),('2026-07-17','2026-07-21'))

def verify_prior(expected,actual):
    if expected!=actual:raise ValueError('Original correction reproduction mismatch')

def run(root,prior):
    if hashlib.sha256(prior.read_bytes()).hexdigest()!=PRIOR_SHA:raise ValueError('Original report digest mismatch')
    verify_prior(json.loads(prior.read_text()),json.loads(json.dumps(previous(root))))
    return run_calendar(root,ALT_FIT,ALT_CAL,ALT_BLOCKS,
                        'Alternate fixed calendar of M83 correction on overlapping reused July supports; no independent holdout or actual fills.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive-root','prior-report','output'):p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.archive_root,a.prior_report)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
