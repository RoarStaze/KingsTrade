"""M214: fixed historical intent risk-cap audit; not a strategy or live rule."""
import argparse,json,math
from collections import defaultdict
from decimal import Decimal as D
from pathlib import Path
from king_envelope_stress import (M108_SHA,M189_SHA,M192_SHA,SOURCE_SHA,checked,
    parse,eligible,days,ts,fit_fixed,probabilities,FEE,resized,replay,
    replay_daily,fit_conditional,frozen_tape,choose,stats,check_tape)

BALANCES=(3,5,2000)

def risk_replay(events,initial):
    if not math.isfinite(initial) or initial<=0:raise ValueError('Invalid hypothetical balance')
    if any(a['close']>=b['close'] for a,b in zip(events,events[1:])):
        raise ValueError('Frozen intents not strictly ordered')
    balance=D(str(initial));accepted=[];blocked=0
    for e in events:
        if choose([e],float(balance)) is None:
            blocked+=1
            continue
        accepted.append(e)
        if e['supported']:
            balance+=D(str(e['qty']))*e['won']-D(str(e['debit']))
    r=stats([(int(e['close']//86400),D(str(e['qty'])),D(str(e['debit'])),e['won'])
             for e in accepted if e['supported']])
    return dict(r,original_intents=len(events),accepted=len(accepted),blocked=blocked)

def run(root,m108,m189,m192):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected source')
    raw=[v for day in d['days'].values() for v in day['data']];items=[parse(v) for v in raw]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:
        raise ValueError('Unexpected paired universe')
    ev={x[2][0]['close']:[v['evidence'] for v in pair] for x,pair in zip(items,raw)}
    orig=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Frozen historical intent bankroll-cap diagnostic; no replacement, sizing change, actual fills or independent holdout. Reused July only.',
             archive_sha=SOURCE_SHA,fees={},no_trade=dict(net=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for fee in FEE:
        early=[];late={k:[] for k in ('factorized','quantity','quantity_squared')}
        for day in range(8,21):
            lo=f'2026-07-{day:02d}';t=ts(lo)
            train=[p for p in orig if eligible(p,t)];target=[p for p in orig if t<=p[0]['close']<t+86400]
            if len(train)<500 or days(train)<7 or dict(training=len(train),matched=len(target))!=m108['daily_coverage'][lo]:
                raise ValueError('M108 daily coverage mismatch')
            for i in (0,1):
                tr=[resized(p[i],ev[p[0]['close']][i],fee) for p in train];tr=[r for r in tr if r['options']]
                ta=[resized(p[i],ev[p[0]['close']][i],fee) for p in target]
                n,s,w=fit_fixed(tr);p=probabilities(ta,(n,s,w))
                if i==0:early.extend(p)
                else:
                    late['factorized'].extend(p)
                    if dict(train=len(tr),matched=len(ta))!=m189['fees'][fee]['coverage'][lo]:
                        raise ValueError('M189 daily coverage mismatch')
                    for k,power in (('quantity',1),('quantity_squared',2)):
                        model,_=fit_conditional(tr,power);late[k].extend(probabilities(ta,(n,s,model)))
        if len(early)!=1226 or any(len(v)!=len(early) for v in late.values()):raise ValueError('Unexpected evaluation count')
        pairs={k:list(zip(early,v)) for k,v in late.items()}
        ref108=m108['results'][fee];ref189=m189['fees'][fee]['results'];ref192=m192['fees'][fee]['mixed']
        variants={
            'm108_480':(pairs['factorized'],(0,),ref108['480']),
            'm108_first':(pairs['factorized'],(0,1),ref108['first']),
            'm189_quantity':(pairs['quantity'],(1,),ref192['quantity']['late_only']),
            'm192_quantity_first':(pairs['quantity'],(0,1),ref192['quantity']['first']),
            'm192_squared_first':(pairs['quantity_squared'],(0,1),ref192['quantity_squared']['first'])
        }
        if json.loads(json.dumps(replay(late['quantity'])))!=ref189['quantity']['replay']:
            raise ValueError('M189 exact replay mismatch')
        out['fees'][fee]={}
        for name,(p,idx,ref) in variants.items():
            if json.loads(json.dumps(replay_daily(p,idx)))!=ref:
                raise ValueError('Exact prior replay mismatch: '+name)
            tape=frozen_tape(p,idx)
            result={str(b):risk_replay(tape,b) for b in BALANCES}
            original=result['2000']
            if original['blocked']:raise ValueError('Control risk cap mismatch')
            check_tape(dict(original=original,original_intents=len(tape)),ref)
            out['fees'][fee][name]=result
            print(fee,name,{k:(v['accepted'],v['supported'],v['wins'],v['net']) for k,v in result.items()},flush=True)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','m108-report','m189-report','m192-report','output'):
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.m108_report,M108_SHA),checked(a.m189_report,M189_SHA),checked(a.m192_report,M192_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
