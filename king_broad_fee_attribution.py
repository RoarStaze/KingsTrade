"""M143: unchanged historical replay fee versus gross-value attribution."""
import argparse,json,math
from pathlib import Path
from king_monotone_price import load,BLOCKS,NAMES,sigmoid,fit_calibrators,replace_probability
from king_broad_reverse import PRIOR_SHA
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts
from king_common_dynamics import fit
from king_joint_depth import probabilities,predict_binary
from king_debit_cap import FEE,resized,replay
from king_debit_attribution import tape,metrics

BANDS=('lt10','10_30','30_70','ge70')

def band(p):
    if not math.isfinite(p) or not 0<p<1:raise ValueError('Invalid historical price')
    return 'lt10' if p<.1 else '10_30' if p<.3 else '30_70' if p<.7 else 'ge70'

def fee_attribution(events):
    qty=notional=spent=payout=net=expected=se=we=0.;supported=0;wins=0
    for r in events:
        q,p,u,y=r['qty'],r['price'],r['supported'],r['won']
        if not all(math.isfinite(v) for v in (q,p,r['spent'],r['net'],r['expected'],r['support_effect'],r['win_effect'])) or q<=0 or not 0<p<1 or u not in (0,1) or y not in (0,1):
            raise ValueError('Invalid recorded intent')
        n=q*p*u;w=q*y*u
        if r['spent']+1e-9<n or not math.isclose(w-r['spent'],r['net'],abs_tol=1e-8):
            raise ValueError('Recorded fee/value mismatch')
        qty+=q*u;notional+=n;spent+=r['spent'];payout+=w;net+=r['net'];expected+=r['expected'];se+=r['support_effect'];we+=r['win_effect']
        supported+=u;wins+=u*y
    gross=payout-notional;fees=spent-notional
    if not math.isclose(gross-fees,net,abs_tol=1e-8) or not math.isclose(net-expected,se+we,abs_tol=1e-8):
        raise ValueError('Aggregate attribution mismatch')
    return dict(intents=len(events),supported=supported,wins=wins,quantity=qty,notional=notional,
        settlement_payout=payout,spent=spent,fees_and_rounding=fees,gross_before_fees=gross,net=net,
        modeled_expected=expected,support_effect=se,win_effect=we)

def describe(rows,prior):
    r=replay(rows)
    if json.loads(json.dumps(r))!=prior['replay']:raise ValueError('Exact original replay mismatch')
    events=tape(rows);m=metrics(events);a=fee_attribution(events)
    if any(round(m[k],5)!=r[k] for k in ('intents','supported','wins','pnl','spent','expected')):raise ValueError('Tape mismatch')
    groups={k:fee_attribution([x for x in events if band(x['price'])==k]) for k in BANDS}
    return dict(aggregate=a,price_bands=groups)

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('Archive coverage mismatch')
    out=dict(scope='Fixed historical modeled fee/value decomposition only, no claims of actual fills or a fee-free strategy.',
        prior_sha=PRIOR_SHA,blocks={},continuous={},authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        allpred={k:[] for k in NAMES};r=[resized(p,ev[p['close']],fee) for p in rows]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);train=[p for p in r if p['options'] and eligible_single(p,a)];target=[p for p in r if a<=p['close']<b]
            orig=prior['blocks'][tag][fee]
            if 'qualification' in orig:continue
            if len(train)!=orig['train'] or len(target)!=orig['evaluation_markets'] or count_days(train)!=orig['train_days']:
                raise ValueError('Prior coverage mismatch')
            models=fit_calibrators(train)
            if models is None:raise ValueError('Prior fit not reproducible')
            log,iso=models;f=probabilities(target,fit(train,8))
            pred=dict(factorized=f,raw_market=replace_probability(f,sigmoid),
                logistic_market=replace_probability(f,lambda x:predict_binary(log,[x])),
                isotonic_market=replace_probability(f,lambda x:iso.predict([x])[0]))
            out['blocks'].setdefault(tag,{})[fee]={k:describe(p,orig['results'][k]) for k,p in pred.items()}
            for k,p in pred.items():allpred[k].extend(p)
        out['continuous'][fee]={k:describe(p,prior['continuous'][fee]['results'][k]) for k,p in allpred.items()}
        print(fee,{k:{n:round(v['aggregate'][n],5) for n in ('gross_before_fees','fees_and_rounding','net','win_effect','support_effect')} for k,v in out['continuous'][fee].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
