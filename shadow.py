"""Prospective-only probability candidates. Never chooses or submits trades."""
import math

VERSION = 'market-relative-v1'
WEIGHTS = (0., .25, .5, .75, 1.)
REGIMES = ('quiet', 'normal', 'volatile')


def regime(features):
    ratio = features[7] / features[2] if features[2] > 0 else 1.
    return 'quiet' if ratio < .7 else 'volatile' if ratio > 1.3 else 'normal'


def pairs(events, asof=math.inf):
    decisions, settled, result = {}, set(), []
    for e in events:
        if e['event'] == 'decision':
            t = e['ticker']
            if t in decisions: raise ValueError('Duplicate decision')
            decisions[t] = e
        elif e['event'] == 'settlement':
            t = e['ticker']
            if t in settled or t not in decisions: raise ValueError('Invalid settlement sequence')
            d = decisions[t]; settled.add(t)
            if not d['time'] < d.get('close', e['time']) <= e['time'] or e['result'] not in ('yes','no'): raise ValueError('Invalid settlement timestamp or result')
            s = d.get('shadow')
            if s and s.get('version') == VERSION and e['time'] < asof:
                result.append((d, int(e['result'] == 'yes')))
    return result


def forecast(events, p, mid, state, asof=math.inf):
    if not all(math.isfinite(v) and 0 <= v <= 1 for v in (p, mid)) or state not in REGIMES: raise ValueError('Invalid forecast inputs')
    history = pairs(events, asof)
    local = [(d,y) for d,y in history if d['shadow']['regime']==state]
    w = .5
    if len(history) >= 100:
        def loss(weight, rows):
            return sum((weight*d['p']+(1-weight)*d['mid']-y)**2 for d,y in rows)/len(rows)
        # Shrink regime-specific scores toward the pooled scores.
        scores = [(.7*loss(a,history)+.3*loss(a,local) if len(local)>=50 else loss(a,history)) for a in WEIGHTS]
        # Fixed temperature and prior; no retrospective tuning.
        raw = [math.exp(-20*(s-min(scores))) for s in scores]
        w = sum(a*b for a,b in zip(WEIGHTS,raw))/sum(raw)
    return dict(version=VERSION, regime=state, fixed=.5*(p+mid), adaptive=w*p+(1-w)*mid, weight=w, training_count=len(history), regime_count=len(local))


def report(events):
    rows=pairs(events); n=len(rows)
    models={'frozen':lambda d:d['p'], 'market':lambda d:d['mid'], 'fixed':lambda d:d['shadow']['fixed'], 'adaptive':lambda d:d['shadow']['adaptive']}
    return dict(version=VERSION,n=n,brier={k:sum((f(d)-y)**2 for d,y in rows)/n if n else None for k,f in models.items()},log_loss={k:sum(-math.log(max(1e-9,min(1.,f(d) if y else 1-f(d)))) for d,y in rows)/n if n else None for k,f in models.items()},accuracy={k:sum((f(d)>=.5)==bool(y) for d,y in rows)/n if n else None for k,f in models.items()})


def markdown(events):
    r=report(events)
    lines=['# Market-relative shadow research','', 'Read-only forecasts; not used for paper trade selection.','',f"Paired settled markets: {r['n']} / 1,000",'', '| Model | Brier | Log loss | Accuracy |','|---|---:|---:|---:|']
    for k,b in r['brier'].items():
        lines.append(f"| {k} | {b:.5f} | {r['log_loss'][k]:.5f} | {r['accuracy'][k]:.2%} |" if b is not None else f'| {k} | — | — | — |')
    return '\n'.join(lines+['','No promotion based on this report alone.',''])
