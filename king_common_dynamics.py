"""M73: common predecision BTC and quote dynamics, fixed joint-value research."""
import argparse,json,math
from pathlib import Path
from statistics import mean
from king_pooled_joint import make_row,load_parts
from king_joint_depth import fit_binary, probabilities,quality,replay_joint,diagnostic
from king_adverse_value import joint_ev
from structural import paired_ci

def expanded(item,ev,lo,hi):
    a=make_row(item,ev,lo,hi)
    f=item['row']['full'];sd=max(f[15],1e-6)
    if any(f[i]<0 for i in (1,3,9,11,15,16,17)) or any(abs(f[i])>1 for i in (25,26,27)):raise ValueError('Invalid normalized dynamics')
    for o in a['options']:
        z=1 if o['side']=='yes' else -1
        x=[z*f[2],f[1],f[3],f[9],f[11],min(5.,f[16]/sd),min(5.,f[17]/sd)]
        x += [z*max(-8.,min(8.,f[i]/(sd*math.sqrt(h)))) for i,h in ((21,30),(23,120),(24,300))]
        x += [z*f[i] for i in (25,26,27)]
        o['x']+=x
    return a

def fit(rows,n):
    xs=[];ys=[];weights=[];cx=[];cy=[];cw=[]
    for r in rows:
        supported=[o for o in r['options'] if o['supported']]
        for o in r['options']:
            xs.append(o['x'][:n]);ys.append(int(o['supported']));weights.append(1/len(r['options']))
        for o in supported:
            cx.append(o['x'][:n]);cy.append(o['won']);cw.append(1/len(supported))
    s,w=fit_binary(xs,ys,weights),fit_binary(cx,cy,cw)
    if s is None or w is None:raise ValueError('Insufficient fit population')
    return (n,s,w)

def paired(a,b):
    if len(a)!=len(b):raise ValueError('Unmatched market counts')
    diffs=[];clock=[]
    for x,y in zip(a,b):
        if x['close']!=y['close'] or len(x['options'])!=len(y['options']):raise ValueError('Unmatched markets')
        if not x['options']:continue
        vals=[]
        for o,p in zip(x['options'],y['options']):
            if any(o[k]!=p[k] for k in ('side','cost','supported','won')):raise ValueError('Unmatched side or outcome')
            z=o['won']-o['cost'] if o['supported'] else 0.
            v=joint_ev(o['s'],o['p']*o['s'],o['cost']);w=joint_ev(p['s'],p['p']*p['s'],p['cost'])
            vals.append((w-z)**2-(v-z)**2)
        diffs.append(mean(vals));clock.append(dict(observed=x['close']))
    return paired_ci(clock,diffs)

def run(root):
    parts,coverage=load_parts(root,row_builder=expanded)
    train=sorted(parts['train'],key=lambda r:r['close']);base=fit(train,8);aug=fit(train,21)
    out=dict(scope='Fixed source dynamics on reused matched public-print-support proxies; no independent holdout or actual fills/orders.',training=len(train),coverage=coverage,results={},quality={},diagnostic={},paired={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for k in ('aug1_22','aug23_30','sept','nov'):
        rows=sorted(parts[k],key=lambda r:r['close']);a,b=probabilities(rows,base),probabilities(rows,aug)
        out['results'][k]=dict(baseline=replay_joint(a),augmented=replay_joint(b));out['quality'][k]=dict(baseline=quality(a),augmented=quality(b));out['diagnostic'][k]=dict(baseline=diagnostic(a),augmented=diagnostic(b));out['paired'][k]=paired(a,b)
        print(k,{n:{q:v[q] for q in ('intents','supported','wins','pnl','spent','drawdown','expected')} for n,v in out['results'][k].items()},out['paired'][k],flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive-root',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():
        raise ValueError('Use a new private external output path')
    report=run(a.archive_root)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
