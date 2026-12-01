from dataclasses import dataclass
from math import isfinite, floor
@dataclass(frozen=True)
class Candidate:
    side: str
    contracts: int
    cost: float
    edge: float

def choose(p, up, down, fee, bankroll, up_depth, down_depth):
    values = (p, up, down, fee, bankroll, up_depth, down_depth)
    if not all(isfinite(x) for x in values) or not 0 <= p <= 1 or not all(0 < x < 1 for x in (up, down)) or min(fee, bankroll, up_depth, down_depth) < 0:
        raise ValueError('Invalid market inputs')
    candidates = []
    for side, prob, ask, depth in [('UP',p,up,up_depth),('DOWN',1-p,down,down_depth)]:
        unit = ask + fee
        edge = prob - unit
        if unit >= 1 or edge < .05:
            continue
        fraction = min(.02, .25 * edge / (1-unit))
        quantity = floor(min(depth, bankroll*fraction/unit))
        if quantity > 0:
            candidates.append(Candidate(side,quantity,quantity*unit,edge))
    return max(candidates,key=lambda c:c.edge,default=None)
