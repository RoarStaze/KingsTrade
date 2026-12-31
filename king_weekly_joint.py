"""M71: fixed causal weekly joint-value research, never a live entry policy."""
import argparse
from pathlib import Path
from datetime import datetime, timedelta, timezone
import json
from king_pooled_joint import load_parts, fit_fixed
from king_joint_depth import probabilities, quality, replay_joint, diagnostic

def week(t):
    d = datetime.fromtimestamp(t, timezone.utc)
    return (d.replace(hour=0, minute=0, second=0, microsecond=0) -
            timedelta(days=d.weekday())).timestamp()

def training_sets(rows, cutoff):
    earlier = [r for r in rows if r['close'] < cutoff and r['receipt'] < cutoff - 1800]
    return earlier, [r for r in earlier if r['close'] >= cutoff - 60 * 86400]

def coverage_ok(rows):
    return len(rows) >= 500 and len({int(r['close']//86400) for r in rows}) >= 7

def run(root):
    parts, source_coverage = load_parts(root)
    rows = sorted([r for rs in parts.values() for r in rs], key=lambda r:r['close'])
    weeks = sorted({week(r['close']) for p,rs in parts.items() if p != 'train' for r in rs})
    fixed, coverage = {}, {}
    for w in weeks:
        earlier, rolling = training_sets(rows, w)
        day = datetime.fromtimestamp(w,timezone.utc).date().isoformat()
        qualified = coverage_ok(earlier) and coverage_ok(rolling)
        coverage[day] = dict(expanding=len(earlier), rolling=len(rolling), qualified=qualified)
        if qualified:
            fixed[w] = {'expanding':fit_fixed(earlier), 'rolling_60d':fit_fixed(rolling)}
    out = dict(scope='Fixed historical causal weekly adaptation on previously examined print support archives; no independent new holdout, actual fills or orders.',
               training_coverage=coverage, source_coverage=source_coverage, results={}, quality={},
               diagnostic={}, evaluation_coverage={}, no_trade=dict(pnl=0.,trades=0),
               authorizes_orders=False, authorizes_promotion=False)
    for p,rs in parts.items():
        if p == 'train':
            continue
        rs = sorted(rs, key=lambda r:r['close'])
        for key in ('results','quality','diagnostic'):
            out[key][p] = {}
        out['evaluation_coverage'][p] = dict(all=len(rs), scored=sum(week(r['close']) in fixed for r in rs))
        for k in ('expanding','rolling_60d'):
            scored = []
            for r in rs:
                w = week(r['close'])
                scored.extend(probabilities([r],fixed[w][k]) if w in fixed else [dict(r,options=[])])
            out['results'][p][k] = replay_joint(scored)
            out['quality'][p][k] = quality(scored)
            out['diagnostic'][p][k] = diagnostic(scored)
    return out

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a = p.parse_args()
    out = a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():
        raise ValueError('Use a new private external output path')
    report = run(a.archive_root)
    with out.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':
    main()
