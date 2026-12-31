"""M212: fixed earlier historical January warmup, not a fresh outcome holdout."""
import argparse,json
from datetime import datetime,timezone,timedelta
from pathlib import Path
from scipy.special import expit

from king_pooled_joint import make_row,stamp
from king_quote_calibration import checked
from king_own_flow_anchor import values
from king_debit_cap import FEE,resized,replay
from king_aug_micro_context import eligible_single,count_days
from king_reverse_factorization import market_example,fit_reverse,summarize
from king_broad_reverse import predict_with_prior
from king_joint_depth import probabilities
from king_common_dynamics import fit
from king_monotone_price import sigmoid
from king_market_intercept import fit_intercept
from king_source_direction import scores
from king_economic_weight import errors,paired_dollars
from king_conditional_price_band import conditional_scores
from king_coinflip_diagnostic import paired_bootstrap
from king_archive_census import register

JAN_SHA='74dd465a9882cec34c64f6ee14c1bdc5e9fb17561ef347b5bd2b8a9fa31f6554'
FEB_SHA='e1b231918489d8907999d8f5e88cc9b3f48fa35f34a69f6201cf28c0217102ba'
M182_SHA='8ec27d4d401e2fac07abc1d90ccee870ab257baa7c402624b2d8bd371ec2ef9f'
NAMES=('base','raw','intercept')
SPECS=(('2026-01-14','2026-02-01',1388,'BTC480_JAN_SIDE_PRICE_CALIBRATION_V1',JAN_SHA),
       ('2026-02-01','2026-03-01',2541,'BTC480_FEB_RECIPE_REPLICATION_V1',FEB_SHA))

def earlier(rows,a):
    return [r for r in rows if r['options'] and eligible_single(r,a)]

def target(rows,a,b):
    return [r for r in rows if a<=r['close']<b]

def load_sources(jan,feb):
    groups=[];ids={};closes={};coverage={}
    for path,(lo,hi,count,policy,sha) in zip((jan,feb),SPECS):
        d=checked(path,sha);start,end=stamp(lo),stamp(hi)
        expected_days={(start+timedelta(days=i)).date().isoformat() for i in range((end-start).days)}
        if set(d['days'])!=expected_days:raise ValueError('Unexpected source dates')
        # The February producer's exact pinned bytes define its day policy.
        # It is validated separately below, without accepting other sources.
        if any(v['policy']!=policy for v in d['days'].values()):
            raise ValueError('Unexpected source policy')
        rows=[];ev={};rawcount=0
        for day,record in sorted(d['days'].items()):
            if record['day']!=day:raise ValueError('Day identity mismatch')
            for item in record['data']:
                row=item['row'];values(item['flow']);x=make_row(item,item['evidence'],start,end)
                if datetime.fromtimestamp(x['close'],timezone.utc).date().isoformat()!=day:
                    raise ValueError('Record in wrong UTC date')
                register(ids,closes,row['ticker'],x['close']);rawcount+=1
                if x['options']:rows.append(x);ev[x['close']]=item['evidence']
        if rawcount!=count:raise ValueError('Unexpected signed source count')
        rows.sort(key=lambda x:x['close'])
        groups.append((rows,ev));coverage[lo]=dict(raw=rawcount,matched=len(rows),sha=sha)
    return groups,coverage

def evaluate(train,test):
    n=sum(bool(r['options']) for r in test);nd=count_days([r for r in test if r['options']])
    out=dict(train=len(train),train_days=count_days(train),target=len(test),feasible=n,target_days=nd)
    if len(train)<1000 or count_days(train)<7 or n<200 or nd<4:
        return dict(out,qualification='INSUFFICIENT_MATCHED_COVERAGE'),None
    x,y=zip(*(market_example(r,8) for r in train));shift=fit_intercept([v[0] for v in x],y)
    m=fit_reverse(train,8)
    if m is None:return dict(out,qualification='INSUFFICIENT_EARLIER_SUPPORT_STATES'),None
    _,_,w,l=m
    pred=dict(base=probabilities(test,fit(train,8)),
              raw=predict_with_prior(test,8,w,l,lambda z:sigmoid(z[0])),
              intercept=predict_with_prior(test,8,w,l,lambda z:float(expit(z[0]+shift))))
    yy=[];pp=[];ii=[];dd=[]
    for r in test:
        if not r['options']:continue
        z,label=market_example(r,8);yy.append(label);pp.append(sigmoid(z[0]));ii.append(float(expit(z[0]+shift)));dd.append(int(r['close']//86400)*86400)
    out.update(shift=shift,results={k:summarize(v) for k,v in pred.items()},
               conditional={k:conditional_scores(v) for k,v in pred.items()},
               dollar_errors={k:errors(v) for k,v in pred.items()},
               forecast=dict(raw=scores(yy,pp),intercept=scores(yy,ii),paired_intercept=paired_bootstrap(yy,ii,pp,dd)))
    return out,pred

def run(jan,feb,reference):
    groups,coverage=load_sources(jan,feb)
    out=dict(scope='Fixed chronological historical Jan warmup transfer to Feb 2026; previously examined by KalshiEdge, no actual fills or independent outcome holdout.',
             source_archive=coverage,fees={},no_trade=dict(net=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        j,f=([resized(r,e[r['close']],fee) for r in rows] for rows,e in groups)
        a,b,c=[stamp(s).timestamp() for s in ('2026-02-01','2026-02-15','2026-03-01')]
        # No previous date outcome from Feb target contributes to Jan-trained evaluation.
        t1=target(f,a,b);t2=target(f,b,c)
        early,_=evaluate(earlier(j,a),t1)
        normal,npred=evaluate(earlier(f,b),t2)
        pooled,ppred=evaluate(earlier(j+f,b),t2)
        ref=reference['blocks']['2026-02-15'][fee]
        if npred is None or any(normal[k]!=ref[k] for k in ('train','train_days','target','target_days','feasible')):
            raise ValueError('M182 Feb exact cohort mismatch')
        for k in NAMES:
            if json.loads(json.dumps(replay(npred[k])))!=ref['results'][k]['replay']:
                raise ValueError('M182 exact replay mismatch')
        for k in ('raw','intercept'):
            if normal['forecast'][k]!=ref['accuracy'][k]:
                raise ValueError('M182 exact directional comparison mismatch')
        out['fees'][fee]=dict(feb_first_half_jan_training=early,
            feb_second_half_feb_training=normal,feb_second_half_pooled_training=pooled,
            second_half_paired_dollar={k:paired_dollars(npred[k],ppred[k]) for k in NAMES} if ppred else {})
        for tag,r in out['fees'][fee].items():
            if 'results' in r:
                print(fee,tag,r['train'],r['target'],{k:(v['replay']['supported'],v['replay']['wins'],v['replay']['pnl']) for k,v in r['results'].items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('jan','feb','m182-report','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(a.jan,a.feb,checked(a.m182_report,M182_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
