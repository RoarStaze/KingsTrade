"""Milestone 21: execution-aware adaptive gate, historical research only."""
import math
from meta import partition, forecasts, refit, propose, feature

SLIPS=(.01,.03,.05)

def gate(r,p,res,t,q,policy):
    if policy is None: return True
    weight,margin,risk=policy
    if not all(math.isfinite(v) and 0<=v<=1 for v in (p,res,q)): return False
    oriented=p if t['side']=='yes' else 1-p
    cost=t['cost']/t['quantity']
    # All inputs are known at the simulated order decision; no outcome or future fill input.
    spread=max(0,r['up_ask']+r['down_ask']-1)
    x=r['x']
    vol=max(0,x[7]/max(x[2],1e-9)-1)
    penalty=risk*(.15*abs(p-res)+.5*max(0,spread-.01)+.015*min(vol,2))
    return weight*q+(1-weight)*oriented-cost>=margin+penalty

def replay(rows,model,policy,slip,cache=None):
    from paper import settle
    if cache is None: cache={}
    balance=peak=2000.; fees=dd=0.; trades=wins=0; available=-math.inf
    for r,p,res in rows:
        if r['observed']<=available: continue
        t=propose(r,p,balance,slip)
        if t is None: continue
        if policy is not None:
            key=tuple(feature(r,p,res,t))
            if key not in cache: cache[key]=float(model.predict_proba([key])[0,1])
            if not gate(r,p,res,t,cache[key],policy): continue
        result='yes' if r['outcome'] else 'no'
        balance+=settle(t,result); trades+=1; wins+=int(t['side']==result); fees+=t['fee']; available=r['settled']
        peak=max(peak,balance); dd=max(dd,1-balance/peak)
    return dict(pnl=balance-2000,trades=trades,wins=wins,fees=fees,drawdown=dd,profit_per_trade=(balance-2000)/trades if trades else None)

def select(results):
    base=results['incumbent']; base_total=sum(r['pnl'] for r in base); base_dd=max(r['drawdown'] for r in base)
    valid=[]
    for name,rs in results.items():
        if name=='incumbent': continue
        if len(rs)!=len(base): raise ValueError('Unpaired execution scenarios')
        if any(r['trades']<.4*b['trades'] or r['pnl']<b['pnl']-max(5,.1*abs(b['pnl'])) for r,b in zip(rs,base)): continue
        if max(r['drawdown'] for r in rs)>base_dd*1.1: continue
        total=sum(r['pnl'] for r in rs)
        if total>base_total: valid.append((total,-max(r['drawdown'] for r in rs),name))
    return max(valid)[2] if valid else 'incumbent'

def evaluate(rows,frozen):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    blocks=partition(rows)
    training=[]
    for history,block in blocks[:2]: training.extend(forecasts(history,block,refit(history)))
    history,validation=blocks[2]
    val=forecasts(history,validation,refit(history))
    cutoff=min(r['observed'] for r in validation)
    x=[]; y=[]
    for r,p,res in training:
        if r['settled']>=cutoff: continue
        t=propose(r,p,2000,.01)
        if t is None: continue
        x.append(feature(r,p,res,t)); y.append(int((t['side']=='yes')==bool(r['outcome'])))
    if len(y)<100 or min(sum(y),len(y)-sum(y))<20: raise ValueError('Insufficient labeled candidate trades')
    model=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=500)).fit(x,y)
    policies={'incumbent':None,'fixed_5pp':(1.,.05,0.)}
    for weight in (.35,.65,1.):
        for margin in (0.,.02,.05):
            for risk in (.5,1.):
                policies[f'adaptive_w{weight}_m{margin}_r{risk}']=(weight,margin,risk)
    cache={}
    vals={k:[replay(val,model,policy,s,cache) for s in SLIPS] for k,policy in policies.items()}
    selected=select(vals)
    history,test=blocks[3]; test=[r for r in test if r['observed']>frozen['training_cutoff']]
    if len(test)<100: raise ValueError('Insufficient post-cutoff test markets')
    te=forecasts(history,test,frozen['models'])
    cache={}
    def results(k): return {str(s):replay(te,model,policies[k],s,cache) for s in SLIPS+(.10,)}
    return dict(scope='Exploratory historical research, 60-second quote proxies, assumed depth and fills; no live promotion',meta_train_candidates=len(y),validation_markets=len(val),test_markets=len(te),test_start=test[0]['observed'],test_end=test[-1]['observed'],candidate_count=len(policies),selected=selected,selected_parameters=policies[selected],validation={k:{str(s):v for s,v in zip(SLIPS,rr)} for k,rr in vals.items()},incumbent=results('incumbent'),fixed_5pp=results('fixed_5pp'),selected_test=results(selected),extra_stress='10 cents slippage is diagnostic only, not used in validation selection')

if __name__=='__main__':
    from residual import main
    main(evaluator=evaluate,output='adaptive_report.json')
