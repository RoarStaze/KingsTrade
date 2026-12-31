"""M78: frozen M75 eight-minute component replication, research only."""
import argparse,json,hashlib
from pathlib import Path
from king_paired_joint import run as original,parse
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_pooled_joint import fit_fixed,load_parts,stamp
from king_joint_depth import probabilities,replay_joint,quality,diagnostic
PRIOR_SHA='ddc6be5f8976de2a8df45f3f2183010b5c431de976cc4de092b280f42a1856f6'

def training_rows(items):
    return [p[0] for _,k,p in sorted(items,key=lambda x:x[2][0]['close']) if k=='train' and all(r['options'] for r in p)]

def validate_prior(ref,now):
    if any(k not in now or now[k]!=v for k,v in ref.items()):raise ValueError('Original frozen report reproduction mismatch')

def run(root,prior):
    if hashlib.sha256(prior.read_bytes()).hexdigest()!=PRIOR_SHA:raise ValueError('Prior report hash mismatch')
    ref=json.loads(prior.read_text());now=json.loads(json.dumps(original(root)))
    validate_prior(ref,now)
    data=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if data['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected source policy')
    items=[parse(v) for day in data['days'].values() for v in day['data']]
    earlier=training_rows(items)
    if len(earlier)!=939:raise ValueError('Original fit mismatch')
    model=fit_fixed(earlier)
    parts,cov=load_parts(root);parts['july21_31']=[p for p in parts['train'] if p['close']>=stamp('2026-07-21').timestamp()]
    out=dict(scope='Frozen M75 480s component only on reused later print proxy outcomes; no independent holdout, actual fills, 240-second replication or order.',training=len(earlier),coverage=cov,results={},quality={},diagnostic={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for k in ('july21_31','aug1_22','aug23_30','sept','nov'):
        a=probabilities(sorted(parts[k],key=lambda r:r['close']),model)
        out['results'][k]=replay_joint(a);out['quality'][k]=quality(a);out['diagnostic'][k]=diagnostic(a)
        print(k, {q:out['results'][k][q] for q in ('markets','intents','supported','wins','pnl','spent','drawdown','expected')},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path)
    p.add_argument('--prior-report',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.archive_root,a.prior_report)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
