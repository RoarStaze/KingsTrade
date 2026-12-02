"""Milestone 31: direct net-settlement-return learning, paper research only."""
import math,json,hashlib
from pathlib import Path
from collections import Counter
import numpy as np
from paper import fee
from horizons import grouped_splits
from king_value import HORIZONS,MARGINS,SLIPS,checkpoint,scan,select,calibration
from information import collect_spot
from synchronized import features,midpoint
from residual import EXPECTED_MODEL

REF_SLIP=.03
REF_QTY=10

def unit_cost(ask,slip):
    if not math.isfinite(ask) or not 0<ask<1 or not math.isfinite(slip) or slip<0:
        raise ValueError('Invalid ask or slippage')
    # Near-boundary quotes remain representable for fitting, but entry rejects
    # an actual ask plus slippage at or above one dollar.
    p=min(.9999,round(ask+slip,4))
    return p+fee(REF_QTY,p)/REF_QTY

def target(r,side,slip):
    if side not in ('yes','no') or r['outcome'] not in (0,1): raise ValueError('Invalid outcome or side')
    y=r['outcome'] if side=='yes' else 1-r['outcome']
    return y-unit_cost(r['target'][side],slip)

def coherent(ev_yes,ev_no,cost_yes,cost_no):
    vals=(ev_yes,ev_no,cost_yes,cost_no)
    if not all(math.isfinite(v) for v in vals): raise ValueError('Invalid estimate')
    # Both sides must refer to a single coherent settlement probability.
    p=((ev_yes+cost_yes)+(1-ev_no-cost_no))/2
    return max(.001,min(.999,p))

def side_features(r,side,slip):
    if side not in ('yes','no'): raise ValueError('Invalid side')
    base=features(r)
    sign=1 if side=='yes' else -1
    m=midpoint(r['target']); g=r['x'][0]
    ask=r['target'][side]; other=r['target']['no' if side=='yes' else 'yes']
    oriented=m if side=='yes' else 1-m
    # Only contemporaneous information; keep original feature vector as context.
    return list(base)+list(r['extra'])+[r['horizon']/15.,sign,oriented,ask,other,
            unit_cost(ask,slip),sign*(g-m),sign*(m-midpoint(r['early'])),
            sign*r['x'][1],sign*r['x'][3],sign*r['x'][4]]

def opportunity_weights(rows,mode):
    if mode not in ('uniform','disagreement'): raise ValueError('Unknown weighting')
    counts=Counter(r['ticker'] for r in rows)
    weights=[(1. if mode=='uniform' else 1.+min(3.,8*abs(r['x'][0]-midpoint(r['target']))))/counts[r['ticker']] for r in rows]
    total=sum(weights)
    return [w*len(rows)/total for w in weights] if total else []

def split_sides(rows,slip,mode):
    weights=opportunity_weights(rows,mode)
    x=[]; y=[]; w=[]
    for r,weight in zip(rows,weights):
        for side in ('yes','no'):
            x.append(side_features(r,side,slip)); y.append(target(r,side,slip)); w.append(weight)
    return x,y,w

def evaluate_policy(rows,ps,cal,slip,margin,limit):
    return scan(rows,ps,cal,slip,margin,limit)

def support_gate(rows,ps,margin):
    s=evaluate_policy(rows,ps,None,.03,margin,False)
    return s['trades']>=60 and s['days']>=7 and s['ci_low']>0

def evaluate(rows,quotes,spot,archive_end,cutoff):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import Ridge,LogisticRegression
    from sklearn.ensemble import HistGradientBoostingRegressor
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    parts={'fit':[r for r in train if r['settled']<boundary and r['observed']-240<boundary],
           'calibration':[r for r in train if r['observed']-240>=boundary],
           'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    expanded={}; coverage={}
    for k,rs in parts.items():
        v=[x for r in rs for h in HORIZONS if (x:=checkpoint(r,quotes.get(r['ticker'],[]),spot,h)) is not None]
        expanded[k]=sorted(v,key=lambda r:r['observed'])
        coverage[k]=dict(markets=len(rs),matched_markets=len({r['ticker'] for r in v}),checkpoints=len(v))
        if k!='extension' and (len(rs)<100 or coverage[k]['matched_markets']<.95*len(rs) or len(v)<.85*len(rs)*len(HORIZONS)):
            raise ValueError('Insufficient causal quote coverage '+k)
    # Baselines use the same features and exact market-level splits as M29.
    def matrix(rs): return [features(r)+r['extra']+[r['horizon']/15.] for r in rs]
    f=expanded['fit']; x=matrix(f)
    m=np.array([midpoint(r['target']) for r in f]); y=np.array([r['outcome'] for r in f])
    weights=opportunity_weights(f,'uniform')
    ridge=make_pipeline(StandardScaler(),Ridge(alpha=50))
    ridge.fit(x,y-m,ridge__sample_weight=weights)
    boost=HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=8,min_samples_leaf=150,l2_regularization=20,random_state=42)
    boost.fit(x,y-m,sample_weight=weights)
    direct=make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=1000))
    direct.fit(x,y,logisticregression__sample_weight=weights)
    models={}
    for mode in ('uniform','disagreement'):
        sx,sy,sw=split_sides(f,REF_SLIP,mode)
        for name,model in [('ridge',make_pipeline(StandardScaler(),Ridge(alpha=50))),
                           ('boost',HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=8,min_samples_leaf=200,l2_regularization=20,random_state=42))]:
            if name=='ridge': model.fit(sx,sy,ridge__sample_weight=sw)
            else: model.fit(sx,sy,sample_weight=sw)
            models['ev_'+name+'_'+mode]=model
    def predict(rs):
        x=matrix(rs); m=np.array([midpoint(r['target']) for r in rs]); out={'market':m.tolist()}
        for name,model in [('ridge',ridge),('boost',boost)]:
            delta=np.clip(model.predict(x),-.25,.25)
            for strength in (.5,1.): out[name+'_'+str(strength)]=np.clip(m+strength*delta,.001,.999).tolist()
        out['direct']=direct.predict_proba(x)[:,1].tolist()
        sx=[side_features(r,s,REF_SLIP) for r in rs for s in ('yes','no')]
        costs=[(unit_cost(r['target']['yes'],REF_SLIP),unit_cost(r['target']['no'],REF_SLIP)) for r in rs]
        for name,model in models.items():
            v=model.predict(sx).reshape(-1,2)
            p=np.array([coherent(a,b,c,d) for (a,b),(c,d) in zip(v,costs)])
            for strength in (.5,1.): out[name+'_'+str(strength)]=np.clip(m+strength*(p-m),.001,.999).tolist()
        return out
    predictions={k:predict(rs) for k,rs in expanded.items() if rs}
    corrections={k:calibration(expanded['calibration'],p) for k,p in predictions['calibration'].items() if k!='market'}
    def scenarios(part,name,mode,margin):
        rs=expanded[part]; ps=predictions[part][name]; cal=corrections[name] if mode=='conservative' else None
        return [evaluate_policy(rs,ps,cal,s,margin,l) for s in SLIPS for l in (False,True)]
    def compact(rs): return [{k:v for k,v in s.items() if k!='entries'} for s in rs]
    validation={}; policies={}; support={}
    for name in corrections:
        for margin in MARGINS:
            support[name+':'+str(margin)]=support_gate(expanded['calibration'],predictions['calibration'][name],margin)
            for mode in ('raw','conservative'):
                key=name+':'+mode+':'+str(margin)
                policies[key]=(name,mode,margin)
                validation[key]=dict(scenarios=compact(scenarios('validation',name,mode,margin)))
    base={k:v for k,v in validation.items() if not k.startswith('ev_')}
    new={k:v for k,v in validation.items() if k.startswith('ev_')}
    chosen={'baseline':select(base),'direct_ev':select(new),'combined':select(validation)}
    result={}
    for part in ('test','extension'):
        if part not in predictions: result[part]=None; continue
        result[part]={k:compact(scenarios(part,*policies[v])) if v else dict(trades=0,pnl=0.,reason='No qualifying policy') for k,v in chosen.items()}
        result[part]['no_trade']=dict(trades=0,pnl=0.)
    # Net-value objective is mathematically related to fair probability, not a new information source.
    return dict(scope='Side-oriented direct net return learning, coherent probability projection; historical paper research only',
                coverage=coverage,policies=len(policies),baseline_policies=len(base),direct_ev_policies=len(new),
                selected=chosen,calibration_support_diagnostic=support,
                validation=validation,results=result)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    quotes=json.load(open('horizon_quotes.json'))
    spot=collect_spot(int(rows[0]['observed'])-3600,int(rows[-1]['observed'])+360)
    report=evaluate(rows,quotes,spot,archive_end,cutoff)
    Path('king_mispricing_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    rank=lambda subset: sorted(subset,key=lambda k:min(s['roi'] for s in report['validation'][k]['scenarios']),reverse=True)[:5]
    top=rank([k for k in report['validation'] if k.startswith('ev_')])+rank([k for k in report['validation'] if not k.startswith('ev_')])
    print(json.dumps({k:v for k,v in report.items() if k!='validation'}|dict(validation_top={k:[{n:s[n] for n in ('trades','pnl','roi','ci_low','missing','rejected')} for s in report['validation'][k]['scenarios']] for k in top}),allow_nan=False))

if __name__=='__main__': main()
