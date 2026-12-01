from dataclasses import dataclass
from math import erf, sqrt, isfinite
from engine import choose

@dataclass(frozen=True)
class Row:
    market: str
    observed: float
    settled: float
    p: float
    up: float
    down: float
    fee: float
    up_depth: float
    down_depth: float
    outcome: int

def probability(distance, sigma_per_sqrt_second, seconds):
    if not all(isfinite(x) for x in (distance,sigma_per_sqrt_second,seconds)) or min(sigma_per_sqrt_second,seconds)<=0:
        raise ValueError('Invalid forecast inputs')
    return .5*(1+erf(distance/(sigma_per_sqrt_second*sqrt(2*seconds))))

def replay(rows, bankroll):
    if not isfinite(bankroll) or bankroll<=0: raise ValueError('Invalid bankroll')
    rows=list(rows)
    for r in rows:
        if not r.market or not all(isfinite(x) for x in (r.observed,r.settled)) or r.observed>=r.settled or r.outcome not in (0,1): raise ValueError('Invalid row')
        choose(r.p,r.up,r.down,r.fee,bankroll,r.up_depth,r.down_depth)
    start=peak=bankroll
    drawdown=0.; trades=wins=0; seen=set(); available=float('-inf'); brier=[]; scored=set()
    for r in sorted(rows,key=lambda x:(x.observed,x.market)):
        if r.market not in scored:
            brier.append((r.p-r.outcome)**2); scored.add(r.market)
        if r.market in seen or r.observed<available: continue
        c=choose(r.p,r.up,r.down,r.fee,bankroll,r.up_depth,r.down_depth)
        if c is None: continue
        won=(c.side=='UP')==bool(r.outcome)
        bankroll+=c.contracts*int(won)-c.cost
        trades+=1; wins+=int(won); seen.add(r.market); available=r.settled
        peak=max(peak,bankroll); drawdown=max(drawdown,1-bankroll/peak)
    return dict(ending_balance=bankroll,net_pnl=bankroll-start,trades=trades,wins=wins,max_settled_drawdown=drawdown,brier=sum(brier)/len(brier) if brier else None,markets=len(scored))
