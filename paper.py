"""Public-data-only prospective paper research. Never submits orders."""
import argparse, hashlib, json, math, os, time, subprocess
from pathlib import Path
from ledger import restore, dashboard
from shadow import forecast as shadow_forecast, regime, markdown as shadow_markdown
import micro

EXPECTED_MODEL='557d741121e56525058d0b7234d9e1dfebf2f304c4da3a0faec65ab4b5285b81'
STATE=Path(os.environ.get('PAPER_STATE_DIR','.')).resolve()
JOURNAL=STATE/'paper_journal.jsonl'

def events():
    return [json.loads(line) for line in JOURNAL.read_text(encoding='utf-8').splitlines() if line.strip()] if JOURNAL.exists() else []
from decimal import Decimal, ROUND_CEILING
from urllib.request import urlopen
from urllib.parse import urlencode, quote

BASE='https://external-api.kalshi.com/trade-api/v2'

def book(payload):
    try:
        b=payload['orderbook_fp']
        def best(side):
            levels=[(float(p),float(q)) for p,q in b[side+'_dollars']]
            if not levels or any(not math.isfinite(p) or not math.isfinite(q) or not 0<p<1 or q<=0 for p,q in levels): raise ValueError('bad level')
            p,q=max(levels)
            return round(1-p,4),math.floor(q)
        yes,no=best('no'),best('yes')
        if yes[0]+no[0]<1-1e-9: return None
        return dict(yes=yes,no=no)
    except (KeyError,TypeError,ValueError,OverflowError): return None

def fee(n,p):
    p=Decimal(str(p))
    return float((Decimal(7)*n*p*(1-p)).to_integral_value(rounding=ROUND_CEILING)/100)

def candidate(p,quotes,balance):
    if not quotes or not math.isfinite(p) or not 0<=p<=1 or not math.isfinite(balance) or balance<=0: return None
    candidates=[]
    for side,prob in [('yes',p),('no',1-p)]:
        ask,depth=quotes[side]; price=round(ask+.01,4)
        if not 0<price<1: continue
        unit=price+.07*price*(1-price); edge=prob-unit
        if edge<.05: continue
        budget=balance*min(.02,.25*edge/(1-unit))
        for n in range(min(10,depth,math.floor(budget/unit)),0,-1):
            f=fee(n,price); cost=n*price+f; net=prob-cost/n
            if cost<=budget and net>=.05:
                candidates.append(dict(side=side,quantity=n,price=price,fee=f,cost=cost,edge=net)); break
    return max(candidates,key=lambda c:(c['edge'],c['side']),default=None)

def on_time(target,request,received):
    return target<=request<=received<=target+15 and received-request<=5

def settle(trade,result):
    if result not in ('yes','no'): raise ValueError('Unverified outcome')
    return 0. if trade is None else trade['quantity']*int(trade['side']==result)-trade['cost']

def get(url,timeout=5):
    with urlopen(url,timeout=timeout) as response: return json.load(response)

def record(event):
    try:
        with JOURNAL.open('a',encoding='utf-8') as f:
            f.write(json.dumps(event,allow_nan=False)+'\n'); f.flush(); os.fsync(f.fileno())
        if os.environ.get('PAPER_STATE_DIR') and event['event']!='error':
            state=restore(events(),EXPECTED_MODEL)
            (STATE/'PAPER_REPORT.md').write_text(dashboard(state),encoding='utf-8')
            (STATE/'SHADOW_REPORT.md').write_text(shadow_markdown(events()),encoding='utf-8')
            (STATE/'MICRO_REPORT.md').write_text(micro.markdown(events()),encoding='utf-8')
            def git(*args):
                subprocess.run(['git','-C',str(STATE),*args],check=True,timeout=60)
            git('add','paper_journal.jsonl','PAPER_REPORT.md','SHADOW_REPORT.md','MICRO_REPORT.md')
            git('commit','-m','Paper checkpoint: '+event['event'])
            git('push','origin','HEAD:refs/heads/paper-state')
    except Exception as exc:
        raise RuntimeError('Paper checkpoint failed; stopping rather than losing state') from exc
    print(json.dumps(event,allow_nan=False),flush=True)

def main(minutes):
    import joblib, numpy as np
    from ml import vector
    from prices import timestamp
    if os.environ.get('PAPER_STATE_DIR') and not JOURNAL.exists(): raise ValueError('Missing durable journal; refusing to reset bankroll')
    model_path='frozen_model.joblib'
    with open(model_path,'rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    if digest!=EXPECTED_MODEL: raise ValueError('Frozen model digest mismatch')
    frozen=joblib.load(model_path)
    state=restore(events(),digest)
    record(dict(event='start',time=time.time(),model_sha256=digest,training_cutoff=frozen['training_cutoff'],balance=state['balance'],mode='paper',fee_multiplier=1,cap=10))
    series=get(BASE+'/series/KXBTC15M')['series']
    if series['fee_type']!='quadratic' or float(series['fee_multiplier'])!=1: raise ValueError('Fee assumption mismatch')
    balance,peak,dd=state['balance'],state['peak'],state['dd']
    pending,seen,scores=state['pending'],state['seen'],state['scores']
    trades,wins=state['trades'],state['wins']
    samples={}; attempts={}
    end=time.time()+minutes*60
    while time.time()<end+900:
        now=time.time()
        for ticker,r in list(pending.items()):
            if now<r['close']: continue
            try:
                m=get(BASE+'/markets/'+quote(ticker,safe=''))['market']
                if m['status'] not in ('settled','finalized') or not m.get('settlement_ts') or m['result'] not in ('yes','no'): continue
                if not r['close']<=timestamp(m['settlement_ts'])<=time.time(): continue
                y=int(m['result']=='yes'); pnl=settle(r['trade'],m['result']); balance+=pnl
                if r['trade']: trades+=1; wins+=int(r['trade']['side']==m['result'])
                peak=max(peak,balance); dd=max(dd,1-balance/peak)
                scores.append(((r['p']-y)**2,(r['mid']-y)**2))
                record(dict(event='settlement',ticker=ticker,time=time.time(),result=m['result'],pnl=pnl,balance=balance))
                del pending[ticker]
            except (OSError,ValueError,KeyError) as e: record(dict(event='error',stage='settlement',ticker=ticker,error=str(e)))
        if now>=end:
            if not pending: break
            time.sleep(10); continue
        try:
            markets=get(BASE+'/markets?'+urlencode(dict(series_ticker='KXBTC15M',status='open',limit=100)))['markets']
            for old in list(attempts):
                if time.time()-attempts[old]>90:
                    attempts.pop(old,None); samples.pop(old,None)
            # Handle the incumbent forecast before any optional depth collection.
            markets.sort(key=lambda m: not (timestamp(m['close_time'])-480<=time.time()<=timestamp(m['close_time'])-470))
            for m in markets:
                ticker=m['ticker']; close=timestamp(m['close_time']); target=close-480
                clock=time.time()
                if ticker not in seen and ticker.startswith('KXBTC15M-') and target-60<=clock<=target-10 and clock-attempts.get(ticker,0)>=10:
                    attempts[ticker]=clock
                    try:
                        payload=get(BASE+'/markets/'+quote(ticker,safe='')+'/orderbook?depth=5',timeout=1.5)
                        received_pre=time.time()
                        if received_pre<target:
                            samples.setdefault(ticker,[]).append(micro.snapshot(payload,clock,received_pre))
                    except (OSError,ValueError,KeyError,TypeError,ArithmeticError):
                        pass
                    continue
                if ticker in seen or not ticker.startswith('KXBTC15M-') or not target<=time.time()<=target+10 or target<=frozen['training_cutoff']: continue
                seen.add(ticker)
                if m.get('strike_type') not in ('greater','greater_or_equal') or not m.get('floor_strike'): record(dict(event='skip',ticker=ticker,reason='unknown strike')); continue
                candles=get('https://data-api.binance.vision/api/v3/klines?'+urlencode(dict(symbol='BTCUSDT',interval='1m',endTime=int(target*1000)-1,limit=40)))
                prices={int(k[0])//1000:float(k[4]) for k in candles if int(k[6])<target*1000}
                x=vector(prices,target,float(m['floor_strike']))
                if x is None: record(dict(event='skip',ticker=ticker,reason='missing features')); continue
                ps=[]
                for model,cal in frozen['models']:
                    p=float(model.predict_proba([x])[0,1]); p=np.clip(p,1e-6,1-1e-6)
                    ps.append(float(cal.predict_proba([[np.log(p/(1-p))]])[0,1]))
                p=sum(ps)/len(ps)
                request=time.time(); raw=get(BASE+'/markets/'+quote(ticker,safe='')+'/orderbook?depth=1'); received=time.time(); q=book(raw)
                if q is None or not on_time(target,request,received): record(dict(event='skip',ticker=ticker,reason='late or invalid book')); continue
                trade=None if any(r['trade'] for r in pending.values()) else candidate(p,q,balance)
                row=dict(event='decision',ticker=ticker,close=close,target=target,request=request,time=received,p=p,mid=(q['yes'][0]+1-q['no'][0])/2,book=q,trade=trade,model_sha256=digest)
                # Shadow predictions never enter the incumbent candidate function.
                try:
                    row['shadow']=shadow_forecast(events(),p,row['mid'],regime(x),asof=received)
                    row['shadow_features']=dict(momentum_3m=x[3],momentum_5m=x[4],volatility_30m=x[2],volatility_5m=x[7],spread=q['yes'][0]+q['no'][0]-1,yes_bid_depth=q['no'][1],no_bid_depth=q['yes'][1],depth_imbalance=(q['no'][1]-q['yes'][1])/max(1,q['no'][1]+q['yes'][1]))
                except (ValueError,KeyError,TypeError,ArithmeticError) as exc:
                    row['shadow_error']=str(exc)
                # Optional microstructure research cannot alter the incumbent trade.
                prior=samples.pop(ticker,[]); attempts.pop(ticker,None)
                row['micro_snapshot_count']=len(prior)
                try:
                    final=micro.snapshot(raw,request,received)
                    f=micro.features(prior,final,target,x)
                    if f is not None:
                        row['micro']=micro.forecast(events(),p,row['mid'],f,received)
                        row['micro_snapshots']=dict(prior=prior,final=final)
                        row['micro_generated_at']=time.time()
                        if row['micro_generated_at']>target+15:
                            row.pop('micro'); row['micro_error']='Late research forecast'
                    else:
                        row['micro_error']='Insufficient eligible pre-deadline snapshots'
                except (ValueError,KeyError,TypeError,ArithmeticError,ImportError) as exc:
                    row['micro_error']=str(exc)
                record(row); pending[ticker]=row
        except (OSError,ValueError,KeyError) as e: record(dict(event='error',stage='market',error=str(e)))
        time.sleep(2)
    report=dict(mode='paper',starting_balance=2000,balance=balance,net_pnl=balance-2000,trades=trades,wins=wins,settled_predictions=len(scores),unsettled=list(pending),max_settled_drawdown=dd,model_brier=sum(x[0] for x in scores)/len(scores) if scores else None,market_brier=sum(x[1] for x in scores)/len(scores) if scores else None,model_sha256=digest)
    record(dict(event='summary',**report))
    with open('paper_report.json','w') as f: json.dump(report,f,indent=2)

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--minutes',type=int,choices=(15,30,60,105),default=30); main(parser.parse_args().minutes)
