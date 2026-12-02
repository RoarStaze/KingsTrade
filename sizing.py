"""Milestone 22: bounded continuous sizing, historical research only."""
import math
from meta import partition, forecasts, refit, propose, feature
from adaptive import gate
from paper import fee, settle

SLIPS=(.01,.03,.05)

def scale(r,p,res,t,q,policy):
    weight,floor,width,risk=policy
    if not all(math.isfinite(v) and 0<=v<=1 for v in (p,res,q)) or width<=0: return 0.
    oriented=p if t['side']=='yes' else 1-p
    cost=t['cost']/t['quantity']
    spread=max(0,r['up_ask']+r['down_ask']-1)
    x=r['x']
    vol=max(0,x[7]/max(x[2],1e-9)-1)
    penalty=risk*(.15*abs(p-res)+.5*max(0,spread-.01)+.015*min(vol,2))
    excess=weight*q+(1-weight)*oriented-cost-floor-penalty
    return max(0.,min(1.,excess/width))

def resize(t,p,quantity,balance):
    if not math.isfinite(p) or not 0<=p<=1 or not math.isfinite(balance) or balance<=0: return None
    price=t['price']; prob=p if t['side']=='yes' else 1-p
    unit=price+.07*price*(1-price)
    if not 0<unit<1 or prob-unit<.05: return None
    budget=balance*min(.02,.25*(prob-unit)/(1-unit))
    for n in range(min(10,t['quantity'],max(0,int(quantity))),0,-1):
        f=fee(n,price); cost=n*price+f; edge=prob-cost/n
        if cost<=budget and edge>=.05:
            return dict(side=t['side'],quantity=n,price=price,fee=f,cost=cost,edge=edge)
    return None

def replay(rows,model,name,policy,slip,cache=None):
    if cache is None: cache={}
    balance=peak=2000.; fees=dd=turnover=0.; trades=wins=contracts=0; available=-math.inf
    max_quantity=0; max_allocation=0.
    for r,p,res in rows:
        if r['observed']<=available: continue
        t=propose(r,p,balance,slip)
        if t is None: continue
        if name!='incumbent':
            key=tuple(feature(r,p,res,t))
            if key not in cache: cache[key]=float(model.predict_proba([key])[0,1])
            q=cache[key]
            if name=='adaptive':
                if not gate(r,p,res,t,q,(1.,.02,1.)): continue
            else:
                fraction=scale(r,p,res,t,q,policy)
                t=resize(t,p,math.floor(t['quantity']*fraction+1e-12),balance)
                if t is None: continue
        result='yes' if r['outcome'] else 'no'
        max_quantity=max(max_quantity,t['quantity']); max_allocation=max(max_allocation,t['cost']/balance)
        balance+=settle(t,result); trades+=1; wins+=int(t['side']==result)
        contracts+=t['quantity']; turnover+=t['cost']; fees+=t['fee']; available=r['settled']
        peak=max(peak,balance); dd=max(dd,1-balance/peak)
    return dict(pnl=balance-2000,trades=trades,wins=wins,contracts=contracts,fees=fees,drawdown=dd,turnover=turnover,profit_per_trade=(balance-2000)/trades if trades else None,profit_per_contract=(balance-2000)/contracts if contracts else None,return_on_turnover=(balance-2000)/turnover if turnover else None,max_quantity=max_quantity,max_allocation=max_allocation)

def select(results):
    base=results['incumbent']; base_total=sum(r['pnl'] for r in base); base_dd=max(r['drawdown'] for r in base)
    valid=[]
    for name,rs in results.items():
        if name=='incumbent': continue
        if len(rs)!=len(base): raise ValueError('Unpaired execution scenarios')
        if any(r['contracts']<.4*b['contracts'] or r['pnl']<b['pnl']-max(5,.1*abs(b['pnl'])) for r,b in zip(rs,base)): continue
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
    policies={'incumbent':None,'adaptive':None}
    for weight in (.5,1.):
        for floor in (0.,.02):
            for width in (.03,.06,.12):
                for risk in (.5,1.):
                    policies[f'sizing_w{weight}_f{floor}_s{width}_r{risk}']=(weight,floor,width,risk)
    cache={}
    vals={k:[replay(val,model,k,policy,s,cache) for s in SLIPS] for k,policy in policies.items()}
    selected=select(vals)
    history,test=blocks[3]; test=[r for r in test if r['observed']>frozen['training_cutoff']]
    if len(test)<100: raise ValueError('Insufficient post-cutoff test markets')
    te=forecasts(history,test,frozen['models'])
    cache={}
    def results(k): return {str(s):replay(te,model,k,policies[k],s,cache) for s in SLIPS+(.10,)}
    return dict(scope='Exploratory historical research; reused 60-second quote proxies, assumed depth and fills; no live promotion',meta_train_candidates=len(y),validation_markets=len(val),test_markets=len(te),test_start=test[0]['observed'],test_end=test[-1]['observed'],candidate_count=len(policies),selected=selected,selected_parameters=policies[selected],validation={k:{str(s):v for s,v in zip(SLIPS,rr)} for k,rr in vals.items()},incumbent=results('incumbent'),adaptive=results('adaptive'),selected_test=results(selected),extra_stress='10 cents slippage is diagnostic only, not used for selection')

if __name__=='__main__':
    from residual import main
    main(evaluator=evaluate,output='sizing_report.json')
