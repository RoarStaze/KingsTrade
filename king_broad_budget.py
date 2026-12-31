"""M144: same fixed M100 direct payoff estimator on broader historical blocks."""
import argparse,json,math
from pathlib import Path
from king_monotone_price import load,BLOCKS
from king_broad_reverse import PRIOR_SHA
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single,count_days
from king_paired_walkforward import ts
from king_debit_cap import FEE,resized,replay
from king_common_dynamics import fit
from king_joint_depth import probabilities
from king_budget_payoff import fit_direct,direct_score,replay_direct,choose,errors
from king_reverse_factorization import summarize

def direct_concentration(rows):
    balance=2000.;available=-math.inf;net=[];n=0;wins=0;intents=0;spent=0.
    for r in rows:
        if r['at']<=available:continue
        a=choose(r,balance)
        if a is None:continue
        intents+=1
        if a['supported']:
            z=a['qty']*a['won']-a['debit'];net.append(z);balance+=z
            n+=1;wins+=a['won'];spent+=a['debit'];available=r['receipt']
    p=replay_direct(rows)
    if not math.isclose(sum(net),p['pnl'],abs_tol=5.1e-6) or (n,wins,intents)!=(p['supported'],p['wins'],p['intents']) or not math.isclose(spent,p['spent'],abs_tol=5.1e-6):
        raise ValueError('Direct replay reconciliation mismatch')
    largest=max([0.]+net)
    return dict(replay=p,largest_win=largest,net_without_biggest_win=sum(net)-largest,leave_one_day_out=[
        min(p['pnl']-v for v in p['daily_net'].values()),max(p['pnl']-v for v in p['daily_net'].values())])

def summary(base,direct):
    return dict(factorized=summarize(base),direct=direct_concentration(direct),budget_payoff_error=errors(direct))

def run(root,prior):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage']:raise ValueError('Unexpected archive coverage')
    out=dict(scope='Fixed M100 budget payoff model on reused broader historical print supports, not actual fills or independent holdout.',
        prior_sha=PRIOR_SHA,archive_coverage=cov,blocks={},continuous={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        r=[resized(p,ev[p['close']],fee) for p in rows];all_base=[];all_direct=[]
        for tag,lo,hi in BLOCKS:
            a,b=ts(lo),ts(hi);train=[p for p in r if p['options'] and eligible_single(p,a)];target=[p for p in r if a<=p['close']<b]
            orig=prior['blocks'][tag][fee];block=dict(train=len(train),target=len(target));out['blocks'].setdefault(tag,{})[fee]=block
            if 'qualification' in orig:block['qualification']='PRIOR_BLOCK_UNQUALIFIED';continue
            if len(train)!=orig['train'] or len(target)!=orig['evaluation_markets'] or count_days(train)!=orig['train_days']:
                raise ValueError('Prior coverage mismatch')
            base=probabilities(target,fit(train,8))
            if json.loads(json.dumps(replay(base)))!=orig['results']['factorized']['replay']:raise ValueError('Exact original factorized replay mismatch')
            direct=direct_score(base,fit_direct(train))
            block.update(summary(base,direct));all_base.extend(base);all_direct.extend(direct)
            print(tag,fee,{k:(block[k]['replay']['supported'],block[k]['replay']['wins'],block[k]['replay']['pnl']) for k in ('factorized','direct')},flush=True)
        if all_base:out['continuous'][fee]=summary(all_base,all_direct)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
