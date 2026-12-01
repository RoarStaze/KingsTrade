from math import isfinite

def evaluate(rows, minimum=100):
    if minimum < 1: raise ValueError('Invalid minimum')
    rows=list(rows)
    for observed, settled, p, y in rows:
        if not all(isfinite(x) for x in (observed,settled,p)) or observed>=settled or not 0<=p<=1 or y not in (0,1): raise ValueError('Invalid row')
    pending=sorted(rows,key=lambda r:r[1]); i=0; counts=[0]*10; wins=[0]*10; result=[]
    for observed, settled, p, y in sorted(rows):
        while i<len(pending) and pending[i][1]<observed:
            _,_,q,z=pending[i]; b=min(9,int(q*10)); counts[b]+=1; wins[b]+=z; i+=1
        if i<minimum: continue
        b=min(9,int(p*10)); calibrated=(wins[b]+10*p)/(counts[b]+10)
        result.append(dict(observed=observed,training_count=i,p=calibrated,baseline=p,outcome=y,brier=(calibrated-y)**2,baseline_brier=(p-y)**2))
    return result
