"""Reconstruct cumulative paper state from append-only, model-pinned events."""
import math

def restore(events, digest):
    balance=peak=2000.; dd=fees=0.; pending={}; seen=set(); scores=[]; trades=wins=correct=0
    for e in events:
        kind=e['event']
        if kind=='start':
            if e['model_sha256']!=digest or not math.isclose(e['balance'],balance,abs_tol=1e-7): raise ValueError('Session identity or balance mismatch')
        elif kind=='decision':
            t=e['ticker']
            if t in seen or e['model_sha256']!=digest or not e['time']<e['close'] or not all(0<=e[k]<=1 for k in ('p','mid')): raise ValueError('Invalid or duplicate decision')
            if e['trade'] and any(r['trade'] for r in pending.values()): raise ValueError('Overlapping paper positions')
            seen.add(t); pending[t]=e
        elif kind=='settlement':
            t=e['ticker']
            if t not in pending or e['result'] not in ('yes','no') or e['time']<pending[t]['close']: raise ValueError('Invalid or duplicate settlement')
            r=pending.pop(t); y=int(e['result']=='yes'); trade=r['trade']
            pnl=0.
            if trade:
                won=int(trade['side']==e['result']); pnl=trade['quantity']*won-trade['cost']; trades+=1; wins+=won; fees+=trade['fee']
            if not math.isclose(pnl,e['pnl'],abs_tol=1e-7) or not math.isclose(balance+pnl,e['balance'],abs_tol=1e-7): raise ValueError('Settlement accounting mismatch')
            balance+=pnl; peak=max(peak,balance); dd=max(dd,1-balance/peak)
            scores.append(((r['p']-y)**2,(r['mid']-y)**2)); correct+=int((r['p']>=.5)==bool(y))
        elif kind=='skip':
            seen.add(e['ticker'])
        elif kind not in ('error','summary'): raise ValueError('Unknown event')
    return dict(balance=balance,peak=peak,dd=dd,pending=pending,seen=seen,scores=scores,trades=trades,wins=wins,fees=fees,correct=correct)

def dashboard(s):
    n=len(s['scores']); trades=s['trades']; balance=s['balance']
    return '\n'.join(['# KingsTrade — cumulative paper research','', '**Simulated results only; no real orders.**','',f'- Starting bankroll: $2,000.00',f'- Settled bankroll: ${balance:,.2f}',f'- Net P&L: ${balance-2000:+,.2f}',f'- Settled trades: {trades}',f'- Wins: {s["wins"]}',f'- Fees on settled trades: ${s["fees"]:.2f}',f'- Settled predictions: {n}',f'- Directional accuracy: {s["correct"]/n:.2%}' if n else '- Directional accuracy: n/a',f'- Model Brier: {sum(x[0] for x in s["scores"])/n:.5f}' if n else '- Model Brier: n/a',f'- Market Brier: {sum(x[1] for x in s["scores"])/n:.5f}' if n else '- Market Brier: n/a',f'- Maximum settled drawdown: {s["dd"]:.2%}',f'- Pending predictions: {len(s["pending"])}','', '[Raw event journal](paper_journal.jsonl)',''])
