"""M76: frozen paired-intent cost and uncertainty diagnostic, research only."""
import argparse,json,hashlib,math,random
from pathlib import Path
from collections import defaultdict
from king_paired_joint import run,parse,replay_pairs
from king_checkpoint_replay import SOURCE_SHA,HORIZONS
from king_quote_calibration import checked
from king_joint_depth import probabilities,choose_fixed
from king_pooled_joint import fit_fixed

def tape(pairs):
    balance=2000.;available=-math.inf;events=[]
    for pair in pairs:
        for i,r in enumerate(pair):
            if r['at']<=available:continue
            x=choose_fixed(r['options'],balance)
            if x is None:continue
            net=x['qty']*(x['won']-x['cost']) if x['supported'] else 0.
            events.append(dict(day=int(r['close']//86400),horizon=HORIZONS[i],side=x['side'],qty=x['qty'],supported=x['supported'],won=x['won'],net=net,spent=x['qty']*x['cost'] if x['supported'] else 0.,expected=x['qty']*x['edge']))
            if x['supported']:balance+=net;available=r['receipt']
            break
    return events

def stress(pairs,events):
    days=sorted({int(x[0]['close']//86400) for x in pairs})
    if not days:raise ValueError('Empty market-day population')
    out={}
    for c in (0.,.01,.03,.05):
        daily=dict.fromkeys(days,0.)
        for e in events:
            daily[e['day']]+=e['net']-c*e['qty']*int(e['supported'])
        values=list(daily.values());total=sum(values)
        interval=None
        if len(values)>=5:
            rng=random.Random(76);boots=sorted(sum(rng.choices(values,k=len(values))) for _ in range(2000))
            interval=dict(low=boots[50],high=boots[1949],days=len(values),resamples=2000)
        loo=[total-v for v in values]
        out[str(c)]=dict(net=total,positive_days=sum(x>0 for x in values),negative_days=sum(x<0 for x in values),interval=interval,leave_one_day_out=[min(loo),max(loo)],daily_net=daily)
    return out

def run_stress(root,past):
    past=Path(past)
    if hashlib.sha256(past.read_bytes()).hexdigest()!='ddc6be5f8976de2a8df45f3f2183010b5c431de976cc4de092b280f42a1856f6':raise ValueError('Original report mismatch')
    prior=json.loads(past.read_text());now=run(root)
    # JSON normalizes dictionary keys to strings.
    normalized=json.loads(json.dumps(now))
    if any(normalized[k]!=v for k,v in prior.items()):raise ValueError('Prior exact reproduction mismatch')
    data=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    items=[parse(v) for day in data['days'].values() for v in day['data']]
    parts=defaultdict(list)
    for _,p,pair in sorted(items,key=lambda x:x[2][0]['close']):
        if p is not None and all(x['options'] for x in pair):parts[p].append(pair)
    models=[fit_fixed([x[i] for x in parts['train']]) for i in (0,1)]
    out=dict(scope='Frozen M75 descriptive cost-only scenario on reused historical print-support proxy; no actual fills, orders, independent holdout.',original_sha=hashlib.sha256(past.read_bytes()).hexdigest(),results={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for p in ('validation','later'):
        pairs=list(zip(*[probabilities([x[i] for x in parts[p]],models[i]) for i in (0,1)]));events=tape(pairs);r=replay_pairs(pairs,(0,1))
        if (len(events)!=r['intents'] or sum(x['supported'] for x in events)!=r['supported'] or sum(x['won'] for x in events if x['supported'])!=r['wins'] or round(sum(x['net'] for x in events),4)!=r['pnl'] or round(sum(x['spent'] for x in events),4)!=r['spent']):raise ValueError('Tape mismatch')
        out['results'][p]=dict(frozen=prior['results'][p]['first'],stress=stress(pairs,events))
        print(p,out['results'][p]['stress'],flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path)
    p.add_argument('--prior-report',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():
        raise ValueError('Use a new private external output path')
    report=run_stress(a.archive_root,a.prior_report)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
