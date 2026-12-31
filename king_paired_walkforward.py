"""M77: fixed causal expanding two-checkpoint value replay, research only."""
import argparse,json
from pathlib import Path
from datetime import datetime,timezone
from king_paired_joint import parse,replay_pairs
from king_checkpoint_replay import SOURCE_SHA,HORIZONS,MODES
from king_quote_calibration import checked
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities,quality,diagnostic
BLOCKS=(('2026-07-08','2026-07-12'),('2026-07-12','2026-07-16'),('2026-07-16','2026-07-21'))

def ts(s):return datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp()
def eligible(pair,cutoff):return pair[0]['close']<cutoff and pair[0]['receipt']<cutoff-1800
def days(pairs):return len({int(p[0]['close']//86400) for p in pairs})

def run(root):
    data=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if data['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    items=[parse(v) for day in data['days'].values() for v in day['data']]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    pairs=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close'])];matched=[p for p in pairs if all(r['options'] for r in p)]
    out=dict(scope='Fixed causal expanding-window two-horizon replay on previously observed July supports; no actual fills/orders or independent holdout.',blocks={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for lo,hi in BLOCKS:
        a,b=ts(lo),ts(hi);train=[p for p in matched if eligible(p,a)];target=[p for p in matched if a<=p[0]['close']<b]
        c=dict(all=sum(a<=p[0]['close']<b for p in pairs),matched=len(target),test_days=days(target),training=len(train),train_days=days(train))
        out['blocks'][lo]=dict(coverage=c)
        if len(train)<500 or days(train)<7 or len(target)<200 or days(target)<4:
            out['blocks'][lo]['qualification']='INSUFFICIENT_MATCHED_COVERAGE';continue
        m=[fit_fixed([p[i] for p in train]) for i in (0,1)]
        rs=[probabilities([p[i] for p in target],m[i]) for i in (0,1)];scored=list(zip(*rs))
        out['blocks'][lo].update(results={k:replay_pairs(scored,ix) for k,ix in MODES.items()},quality={str(h):quality(r) for h,r in zip(HORIZONS,rs)},diagnostic={str(h):diagnostic(r) for h,r in zip(HORIZONS,rs)})
        print(lo,c,{k:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected','intents_by_horizon')} for k,v in out['blocks'][lo]['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
