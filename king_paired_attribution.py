"""M82: fixed four-minute proxy profit attribution, no policy change."""
import argparse,json,hashlib,math
from pathlib import Path
from collections import defaultdict
from king_paired_joint import run as m75
from king_paired_walkforward import run as m77
from king_paired_joint_state import cohort_blocks
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities,choose_fixed
EDGES=(0.,.1,.3,.5,.7,.9,1.)
def group(price):
    for a,b in zip(EDGES,EDGES[1:]):
        if a<=price<b:return f'{a:.1f}-{b:.1f}'
    raise ValueError('Invalid contract price')
def tape(rows):
    balance=2000.;available=-math.inf;entries=[]
    for r in rows:
        if r['at']<=available:continue
        o=choose_fixed(r['options'],balance)
        if not o:continue
        q=o['qty'];s=int(o['supported']);p=o['p'];sp=o['s'];c=o['cost'];won=o['won']
        net=q*s*(won-c);expected=q*sp*(p-c);support_effect=q*(s-sp)*(p-c);win_effect=q*s*(won-p)
        if not math.isclose(net-expected,support_effect+win_effect,abs_tol=1e-9):raise ValueError('Attribution mismatch')
        entries.append(dict(observed=r['close'],side=o['side'],price=o['price'],qty=q,supported=s,won=won,p=p,s=sp,cost=c,net=net,expected=expected,support_effect=support_effect,win_effect=win_effect))
        if s:balance+=net;available=r['receipt']
    return entries
def totals(rows):
    n=len(rows);q=sum(x['qty'] for x in rows);sq=sum(x['qty']*x['supported'] for x in rows);w=sum(x['qty']*x['supported']*x['won'] for x in rows)
    return dict(intents=n,supported=sum(x['supported'] for x in rows),wins=sum(x['supported']*x['won'] for x in rows),modeled_expected=sum(x['expected'] for x in rows),net=sum(x['net'] for x in rows),spent=sum(x['qty']*x['supported']*x['cost'] for x in rows),
                expected_support=sum(x['qty']*x['s'] for x in rows)/q if q else None,realized_support=sq/q if q else None,
                predicted_supported_win=sum(x['qty']*x['supported']*x['p'] for x in rows)/sq if sq else None,realized_supported_win=w/sq if sq else None,
                support_effect=sum(x['support_effect'] for x in rows),win_effect=sum(x['win_effect'] for x in rows),
                days=len({int(x['observed']//86400) for x in rows}),sparse=n<20)

def run(root,p,q):
    if hashlib.sha256(p.read_bytes()).hexdigest()!='ddc6be5f8976de2a8df45f3f2183010b5c431de976cc4de092b280f42a1856f6' or hashlib.sha256(q.read_bytes()).hexdigest()!='e04f6395b0b048b0ddad0e461376150beee01388b215117dd13ef6ee7c8b2682':raise ValueError('Prior digest mismatch')
    old=json.loads(p.read_text());new=json.loads(json.dumps(m75(root)))
    if any(new[k]!=v for k,v in old.items()):raise ValueError('M75 reproduction mismatch')
    old77=json.loads(q.read_text());new77=json.loads(json.dumps(m77(root)))
    if old77!=new77:raise ValueError('M77 reproduction mismatch')
    out=dict(scope='Selected 240-second historical proxy attribution only; no new policy, independent holdout, actual fills or orders.',blocks={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for k,(train,target) in cohort_blocks(root).items():
        m=fit_fixed([p[1] for p in train]);a=probabilities([p[1] for p in target],m);rs=tape(a)
        base=old['results'][k.split('_')[1]]['240'] if k.startswith('static') else old77['blocks'][k.removeprefix('expanding_')]['results']['240']
        t=totals(rs)
        if (t['intents']!=base['intents'] or t['supported']!=base['supported'] or t['wins']!=base['wins'] or round(t['net'],4)!=base['pnl'] or round(t['modeled_expected'],4)!=base['expected'] or round(t['spent'],4)!=base['spent']):raise ValueError('Tape mismatch')
        price=defaultdict(list);side=defaultdict(list)
        for x in rs:price[group(x['price'])].append(x);side[x['side']].append(x)
        out['blocks'][k]=dict(overall=t,drawdown=base['drawdown'],price={f'{a:.1f}-{b:.1f}':totals(price[f'{a:.1f}-{b:.1f}']) for a,b in zip(EDGES,EDGES[1:])},side={a:totals(side[a]) for a in ('yes','no')},daily_net=base['daily_net'])
        print(k,t,{n:{a:v[a] for a in ('intents','supported','wins','net')} for n,v in out['blocks'][k]['price'].items()},flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive-root','m75-report','m77-report','output'):p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.archive_root,a.m75_report,a.m77_report)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
