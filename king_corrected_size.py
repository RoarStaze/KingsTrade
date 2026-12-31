"""M88: frozen four-minute corrected intent size and rounded-fee sensitivity."""
import argparse,json
from decimal import Decimal as D
from pathlib import Path
from king_corrected_stress import verify_digests,reconcile
from king_paired_calibration import run as m83,positive_supported,correction,adjusted
from king_paired_calendar import run as m84,ALT_FIT,ALT_CAL,ALT_BLOCKS
from king_paired_joint import parse
from king_paired_walkforward import eligible,ts
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities
from king_paired_attribution import tape,totals
from paper import fee

SIZES=('0.1','1','10')
SCENARIOS=('cent','unrounded')

def screen(ev,side,price,q):
    if side not in ('yes','no') or not 0<price<1 or q<=0:raise ValueError('Invalid support screen')
    return sum((D(v) for p,v in ev['post'][side] if D(p)<=D(str(price))),D(0))>=q

def cost_at_size(size,price,scenario):
    q=D(size);p=D(str(price))
    if not q.is_finite() or not 0<q<=10 or not 0<p<1 or scenario not in SCENARIOS:raise ValueError('Invalid fixed fee scenario')
    f=D(str(fee(q,price))) if scenario=='cent' else D('.07')*q*p*(1-p)
    return q*p+f

def scenario(events,by_close,size,kind):
    q=D(size);fixed=screened=fw=sw=conditional_clear=0;fixed_net=screened_net=fixed_spent=screened_spent=fee_sum=D(0)
    for e in events:
        c=cost_at_size(size,e['price'],kind);cost=c/q
        if e['p']-float(cost)>=.05 and e['s']*(e['p']-float(cost))>=.05:conditional_clear+=1
        support=screen(by_close[e['observed']],e['side'],e['price'],q)
        if size=='10' and support!=bool(e['supported']):raise ValueError('Original quantity support mismatch')
        net=q*e['won']-c
        if e['supported']:
            fixed+=1;fw+=e['won'];fixed_net+=net;fixed_spent+=c
        if support:
            screened+=1;sw+=e['won'];screened_net+=net;screened_spent+=c;fee_sum+=c-q*D(str(e['price']))
    return dict(intents=len(events),frozen_supported=fixed,frozen_wins=fw,frozen_net=float(fixed_net),frozen_spent=float(fixed_spent),
                rescreen_supported=screened,rescreen_wins=sw,rescreen_net=float(screened_net),rescreen_spent=float(screened_spent),rescreen_fee=float(fee_sum),
                clears_original_probability_gates=conditional_clear,
                rescreen_roi=float(screened_net/screened_spent) if screened_spent else None)

def run(root,p,q):
    verify_digests(p,q)
    r83=json.loads(p.read_text());r84=json.loads(q.read_text())
    if json.loads(json.dumps(m83(root)))!=r83 or json.loads(json.dumps(m84(root,p)))!=r84:raise ValueError('Prior report reproduction mismatch')
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    raw=[v for day in d['days'].values() for v in day['data']]
    items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    by_close={x[2][1]['close']:v[1]['evidence'] for x,v in zip(items,raw)}
    pairs=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Frozen corrected four-minute intent fee and quantity sensitivity only; lower quantity rescreen is not a new bankroll replay or an actual fill. Reused targets, no orders.',calendars={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for name,fit_cut,cal_cut,blocks,ref in (('original','2026-07-08','2026-07-12',(('2026-07-12','2026-07-16'),('2026-07-16','2026-07-21')),r83),('alternate',ALT_FIT,ALT_CAL,ALT_BLOCKS,r84)):
        a,b=ts(fit_cut),ts(cal_cut);train=[x for x in pairs if eligible(x,a)];cal=[x for x in pairs if a<=x[0]['close']<b and eligible(x,b)]
        m=fit_fixed([x[1] for x in train]);shift=correction(positive_supported(probabilities([x[1] for x in cal],m)))
        if shift!=ref['intercept']:raise ValueError('Frozen shift mismatch')
        out['calendars'][name]={}
        for lo,hi in blocks:
            p1=[x for x in pairs if ts(lo)<=x[0]['close']<ts(hi)]
            r=adjusted(probabilities([x[1] for x in p1],m),shift);events=tape(r);orig=ref['blocks'][lo]['results']['corrected'];reconcile(totals(events),orig)
            st={f'{sz}:{kind}':scenario(events,by_close,sz,kind) for sz in SIZES for kind in SCENARIOS}
            base=st['10:cent']
            if round(base['frozen_net'],4)!=orig['pnl'] or round(base['frozen_spent'],4)!=orig['spent']:raise ValueError('Original fee replay mismatch')
            out['calendars'][name][lo]=st
            print(name,lo,{k:{a:round(v[a],5) if isinstance(v[a],float) else v[a] for a in ('frozen_net','rescreen_net','rescreen_supported','clears_original_probability_gates')} for k,v in st.items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive-root','m83-report','m84-report','output'):p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.archive_root,a.m83_report,a.m84_report)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
