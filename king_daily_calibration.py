"""M105: daily earlier out-of-fit conditional calibration research."""
from pathlib import Path
import argparse,json,hashlib
from king_daily_transfer import summarize,score_days
from king_paired_walkforward import ts
from king_paired_calibration import positive_supported,correction,adjusted
from king_debit_cap import replay
from king_joint_depth import quality,diagnostic
from king_common_dynamics import paired
from king_debit_attribution import tape,metrics

def prior_points(rows,t):
    return positive_supported([r for r in rows if r['close']<t and r['receipt']<t-1800])
def day_offset(points):
    if len({int(r['close']//86400) for r in points})<5:return None
    return correction(points)
def run(root,p):
    if hashlib.sha256(p.read_bytes()).hexdigest()!='5fdf0da40baa8b648d3b7d242a5de257005c2f4bc7a3c141c1c84af82e454462':raise ValueError('Prior digest mismatch')
    old=json.loads(p.read_text());out0,pred=score_days(root);now=json.loads(json.dumps(summarize(out0,pred)))
    if any(now[k]!=v for k,v in old.items()):raise ValueError('Original reproduction mismatch')
    out=dict(scope='Causal earlier OOF conditional calibration on reused daily four-minute historical support proxies; no actual fills/orders or independent holdout.',coverage={},results={},quality={},diagnostic={},concentration={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    scored={k:[] for k in ('base','base_corrected','prior','prior_corrected')}
    for day in range(13,21):
        lo=f'2026-07-{day:02d}';t=ts(lo)
        pts={k:prior_points(pred[k],t) for k in ('base','prior')}
        shifts={k:day_offset(p) for k,p in pts.items()}
        current={k:[r for r in pred[k] if t<=r['close']<t+86400] for k in ('base','prior')}
        if [r['close'] for r in current['base']]!=[r['close'] for r in current['prior']]:raise ValueError('Unmatched target calendar')
        out['coverage'][lo]=dict(matched=len(current['base']),correction_support={k:len(p) for k,p in pts.items()},shifts=shifts,qualified=all(s is not None for s in shifts.values()))
        if any(s is None for s in shifts.values()):continue
        for k in ('base','prior'):
            scored[k].extend(current[k]);scored[k+'_corrected'].extend(adjusted(current[k],shifts[k]))
        print(lo,out['coverage'][lo],flush=True)
    if not scored['base']:return dict(out,qualification='INSUFFICIENT_PRIOR_CALIBRATION')
    for k,rr in scored.items():
        r=replay(rr);t=metrics(tape(rr))
        if any(round(t[z],5)!=r[z] for z in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
        out['results'][k]=r;out['quality'][k]=quality(rr);out['diagnostic'][k]=diagnostic(rr);out['concentration'][k]=dict(overall=t,leave_one_day_out=[min(r['pnl']-x for x in r['daily_net'].values()),max(r['pnl']-x for x in r['daily_net'].values())])
    out['paired']={k:paired(scored[k],scored[k+'_corrected']) for k in ('base','prior')}
    print({k:{z:r[z] for z in ('intents','supported','wins','pnl','spent','drawdown','expected')} for k,r in out['results'].items()},flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive-root','prior-report','output'):p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external report path')
    report=run(a.archive_root,a.prior_report)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
