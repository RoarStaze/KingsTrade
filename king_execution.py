"""M35: targeted historical trade prints and one-second spot evidence. No orders."""
import math,json,gzip,time,hashlib,os
from pathlib import Path
from collections import Counter
from statistics import mean
from datetime import datetime
from urllib.parse import urlencode
from urllib.error import HTTPError,URLError
from quotes import fetch_json
from king_value import scan,select
from king_late import qualifies
from horizons import grouped_splits
from integrity import window
from structural import paired_ci
from residual import EXPECTED_MODEL

BASE='https://external-api.kalshi.com/trade-api/v2'
SPOT='https://data-api.binance.vision/api/v3'
DELAYS=(1,3,5,10,30,60)
SCENARIOS=((.01,False),(.01,True),(.03,False),(.03,True))
GROUPS=('base','spot','prints','combined')
MARGINS=(.01,.03,.05)

def timestamp(s):
    d=datetime.fromisoformat(s.replace('Z','+00:00'))
    if d.tzinfo is None: raise ValueError('Naive timestamp')
    return d.timestamp()

def parse_trade(r,ticker):
    if r['ticker']!=ticker: raise ValueError('Wrong market trade')
    if r.get('is_block_trade') is True: return None
    side=r.get('taker_outcome_side') or r.get('taker_side')
    p=float(r['yes_price_dollars']); no=float(r['no_price_dollars'])
    qty=float(r['count_fp']); t=timestamp(r['created_time'])
    if not all(math.isfinite(v) for v in (p,no,qty,t)) or not 0<=p<=1 or abs(p+no-1)>1e-6 or qty<=0 or side not in ('yes','no') or not r['trade_id']:
        raise ValueError('Malformed trade')
    return dict(t=t,p=p,qty=qty,side=side,id=r['trade_id'])

def parse_second(k):
    try:
        t=int(k[0]); end=int(k[6]); unit=1000000 if t>=10**15 else 1000
        if t%unit or end!=t+unit-1: return None
        p,v,b=map(float,(k[4],k[5],k[9])); n=int(k[8])
        if not all(math.isfinite(x) for x in (p,v,b)) or p<=0 or not 0<=b<=v or n<0: return None
        return dict(t=t//unit,end=t//unit+1,close=p,volume=v,buy=b,trades=n)
    except (ValueError,TypeError,IndexError,OverflowError): return None

def pre_features(e,seconds,trades):
    t=int(e['observed']); sign=1 if e['side']=='yes' else -1
    # One-second exclusion buffer. No print or completed bar at/after t-1.
    b={}
    for r in seconds:
        if t-61<=r['t']<t-1 and r['end']<=t-1:
            if r['t'] in b: raise ValueError('Duplicate second')
            b[r['t']]=r
    if set(b)!=set(range(t-61,t-1)): return None
    v=[b[k] for k in sorted(b)]
    k=sorted((r for r in trades if t-61<=r['t']<t-1),key=lambda r:(r['t'],r['id']))
    if not k or len({r['id'] for r in k})!=len(k) or t-k[-1]['t']>10: return None
    def move(n): return sign*10000*math.log(v[-1]['close']/v[-n-1]['close'])
    def flow(n):
        xs=v[-n:]; volume=sum(r['volume'] for r in xs)
        return sign*(2*sum(r['buy'] for r in xs)/volume-1) if volume else 0.
    def tradeflow(n):
        xs=[r for r in k if r['t']>=t-1-n]; volume=sum(r['qty'] for r in xs)
        return sum(r['qty']*(1 if r['side']==e['side'] else -1) for r in xs)/volume if volume else 0.
    def op(r): return r['p'] if e['side']=='yes' else 1-r['p']
    last=op(k[-1])
    return dict(spot=[move(5),move(15),move(30),flow(5),flow(15),flow(60),math.log1p(sum(r['trades'] for r in v[-15:]))],
                prints=[last-e['market'],last-op(k[0]),tradeflow(5),tradeflow(15),tradeflow(60),math.log1p(sum(r['qty'] for r in k)),t-k[-1]['t']],
                pre_print_count=len(k))

def markouts(e,trades):
    t=e['observed']; out={}
    for d in DELAYS:
        # First public print in a five-second interval following the delay.
        # This is not an available quote, queue position, or counterfactual fill.
        eligible=[r for r in trades if t+d<=r['t']<t+d+5]
        if not eligible: out[str(d)]=None; continue
        first=min(r['t'] for r in eligible)
        same=[r for r in eligible if r['t']==first]
        p=sum((r['p'] if e['side']=='yes' else 1-r['p'])*r['qty'] for r in same)/sum(r['qty'] for r in same)
        out[str(d)]=dict(price=p,change=p-e['ask'],elapsed=first-t,contracts_printed=sum(r['qty'] for r in same))
    return out

def get(url):
    time.sleep(.20)
    return fetch_json(url)

def collect_seconds(t):
    q=urlencode(dict(symbol='BTCUSDT',interval='1s',startTime=(t-61)*1000,endTime=t*1000-1,limit=1000))
    raw=get(SPOT+'/klines?'+q)
    if not isinstance(raw,list): raise ValueError('Invalid spot payload')
    out=[parse_second(k) for k in raw]
    if any(r is None for r in out): raise ValueError('Malformed one-second bar')
    return out

def collect_trades(e,cutoff):
    t=int(e['observed']); start=t-62; stop=t+66
    paths=[]
    if start<cutoff: paths.append(('/historical/trades',start,min(stop,math.ceil(cutoff)+1)))
    if stop>=cutoff: paths.append(('/markets/trades',max(start,math.floor(cutoff)-1),stop))
    out={}
    for path,lo,hi in paths:
        cursor=''; seen=set()
        for _ in range(20):
            q=dict(ticker=e['ticker'],min_ts=lo,max_ts=hi,limit=1000,is_block_trade='false')
            if cursor: q['cursor']=cursor
            payload=get(BASE+path+'?'+urlencode(q))
            for raw in payload['trades']:
                r=parse_trade(raw,e['ticker'])
                if r is None or not start<=r['t']<stop: continue
                if r['id'] in out and out[r['id']]!=r: raise ValueError('Conflicting duplicate trade')
                out[r['id']]=r
            cursor=payload['cursor']
            if not cursor: break
            if cursor in seen: raise ValueError('Repeated trade cursor')
            seen.add(cursor)
        else: raise ValueError('Trade pagination cap exceeded; incomplete window')
    return sorted(out.values(),key=lambda r:(r['t'],r['id']))

def reconstruct(e,settled,next_quote):
    a=e['ask']; other=round(a+1-2*e['market'],8)
    if not 0<a<1 or not 0<other<1 or a+other<1-1e-8: raise ValueError('Invalid reconstructed quote')
    side=e['side']
    if side not in ('yes','no') or e['won'] not in (0,1): raise ValueError('Invalid event')
    return dict(ticker=e['ticker'],observed=e['observed'],horizon=e['horizon'],settled=settled,
                outcome=e['won'] if side=='yes' else 1-e['won'],
                target={side:a,'no' if side=='yes' else 'yes':other},next=next_quote)

def select_supported(results):
    return select({k:dict(scenarios=v['scenarios']) for k,v in results.items() if v['calibration_supported']})

def design(e,f,group):
    def logit(p):
        p=max(.001,min(.999,p)); return math.log(p/(1-p))
    base=[logit(e['market']),logit(e['probability'])-logit(e['market']),e['horizon']]
    return base+(f['spot'] if group in ('spot','combined') else [])+(f['prints'] if group in ('prints','combined') else [])

def fit_models(events):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    y=[e['won'] for e,f,r in events]
    if len(y)<60 or len({e['observed']//86400 for e,f,r in events})<7 or min(sum(y),len(y)-sum(y))<10: return {}
    models={}
    for group in GROUPS:
        model=make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=1000))
        models[group]=model.fit([design(e,f,group) for e,f,r in events],y)
    return models

def simulate(events,days,group,model,margin,slip,screen):
    rs=[]; ps=[]
    # Retain zero-trade days, using neutral synthetic rows solely for day accounting.
    for day in sorted(days):
        rs.append(dict(ticker='day:'+str(day),observed=day*86400,settled=day*86400,horizon=0,outcome=0,target=dict(yes=.51,no=.51)))
        ps.append(.5)
    for e,f,r in events:
        p=e['probability'] if group=='raw' else float(model.predict_proba([design(e,f,group)])[0,1])
        # Reject the original opportunity rather than reverse it.
        p=max(e['market'],p)
        rs.append(r); ps.append(p if e['side']=='yes' else 1-p)
    result=scan(rs,ps,None,slip,margin,screen)
    return {k:v for k,v in result.items() if k!='entries'}

def summarize_markouts(events):
    out={}
    for d in DELAYS:
        vals=[(e,m[str(d)]) for e,m in events if m[str(d)] is not None]
        out[str(d)]=dict(observed=len(vals),missing=len(events)-len(vals))
        if vals:
            out[str(d)]['mean_change']=mean(m['change'] for e,m in vals)
            out[str(d)]['interval']=paired_ci([e for e,m in vals],[m['change'] for e,m in vals])
            out[str(d)]['negative_fraction']=mean(m['change']<0 for e,m in vals)
            out[str(d)]['win_rate_when_negative']=mean([e['won'] for e,m in vals if m['change']<0]) if any(m['change']<0 for e,m in vals) else None
    return out

class ResumeWindows:
    """Stream complete records from an interrupted gzip journal in frozen event order."""
    def __init__(self,path,keys):
        self.path=Path(path) if path else None
        self.rank={k:i for i,k in enumerate(keys)}
        if len(self.rank)!=len(keys): raise ValueError('Duplicate frozen event key')
        self.previous=-1; self.pending=None; self.file=None
        self.reused=0; self.truncated=False

    def __enter__(self):
        if self.path is not None:
            self.file=gzip.open(self.path,'rb')
        return self

    def __exit__(self,*args):
        if self.file is not None: self.file.close()

    def advance(self):
        if self.file is None: return None
        try:
            line=self.file.readline()
        except EOFError:
            # A cancelled writer may not have emitted the gzip trailer.
            # Recover only newline-terminated JSON records; refetch the rest.
            self.truncated=True
            return None
        if not line: return None
        if not line.endswith(b'\n'):
            self.truncated=True
            return None
        r=json.loads(line)
        k=(r['part'],r['ticker'],r['observed'])
        if k not in self.rank or self.rank[k]<=self.previous:
            raise ValueError('Foreign, duplicate or out-of-order resume event')
        if not isinstance(r['seconds'],list) or not isinstance(r['trades'],list):
            raise ValueError('Malformed resume window')
        self.previous=self.rank[k]
        return (k,r)

    def take(self,key):
        if key not in self.rank: raise ValueError('Unknown requested event')
        if self.pending is None: self.pending=self.advance()
        if self.pending is None: return None
        k,r=self.pending
        if self.rank[k]<self.rank[key]: raise ValueError('Unconsumed resume event')
        if k!=key: return None
        self.pending=None; self.reused+=1
        return r

    def finish(self):
        if self.pending is not None or self.advance() is not None:
            raise ValueError('Unconsumed resume record')

def evaluate(prior,rows,quotes,archive_end,cutoff,trade_cutoff,resume_path=None):
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    parts={'fit':[r for r in train if r['settled']<boundary and r['observed']-240<boundary],
           'calibration':[r for r in train if r['observed']-240>=boundary],
           'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    matched={}; all_events={}; coverage={}; diagnostics={}; days={}
    # Do not let fetch success, outcomes or post-decision observations change the frozen event universe.
    keys=[(part,e['ticker'],e['observed']) for part in parts for e in prior['diagnostic'][part]['0.03']['records']]
    with ResumeWindows(resume_path,keys) as cache, gzip.open('king_execution_windows.jsonl.gz','wt',encoding='utf-8') as journal:
        for part,rs in parts.items():
            lookup={r['ticker']:r for r in rs}; days[part]={int(r['observed']//86400) for r in rs}
            es=prior['diagnostic'][part]['0.03']['records']
            if len(es)!=prior['diagnostic'][part]['0.03']['markets'] or len({e['ticker'] for e in es})!=len(es): raise ValueError('Frozen event mismatch')
            matched[part]=[]; all_events[part]=[]; marks=[]; errors=Counter(); reused=fetched=0
            for i,e in enumerate(es):
                r=lookup[e['ticker']]
                t=int(e['observed'])
                if t!=int(r['observed'])+480-e['horizon']*60 or r['settled']<t: raise ValueError('Frozen event timestamp mismatch')
                w=window(quotes.get(e['ticker'],[]),t)
                q=reconstruct(e,r['settled'],w['next'] if w else None)
                if q['outcome']!=r['outcome']: raise ValueError('Frozen outcome mismatch')
                all_events[part].append((e,None,q))
                cached=cache.take((part,e['ticker'],e['observed']))
                try:
                    if cached is None:
                        b=collect_seconds(t); k=collect_trades(e,trade_cutoff); fetched+=1
                    else:
                        b=cached['seconds']; k=cached['trades']; reused+=1
                    f=pre_features(e,b,k); m=markouts(e,k)
                    marks.append((e,m))
                    journal.write(json.dumps(dict(part=part,ticker=e['ticker'],observed=t,seconds=b,trades=k),allow_nan=False)+'\n'); journal.flush()
                    if f is None: errors['incomplete_pre_window']+=1
                    else: matched[part].append((e,f,q))
                except (HTTPError,URLError,TimeoutError,ValueError,KeyError,TypeError) as exc:
                    errors[type(exc).__name__+':'+str(exc)[:160]]+=1
                    if isinstance(exc,HTTPError) and exc.code in (403,418,451):
                        raise RuntimeError('Public source inaccessible or rate banned; stop instead of retrying') from exc
                if (i+1)%25==0 or i+1==len(es): print(f'{part}: {i+1}/{len(es)} processed, {len(matched[part])} matched, {reused} reused, {fetched} fetched',flush=True); journal.flush()
            coverage[part]=dict(events=len(es),matched=len(matched[part]),fraction=len(matched[part])/len(es) if es else 0.,errors=dict(errors),reused=reused,fetched=fetched)
            diagnostics[part]=summarize_markouts(marks)
        cache.finish()
        resume=dict(reused=cache.reused,truncated_source=cache.truncated)
    models=fit_models(matched['fit'])
    covered=all(coverage[k]['fraction']>=.8 for k in ('fit','calibration','validation','test'))
    def scenarios(part,group,margin,stress=False,full=False):
        es=all_events[part] if full else matched[part]
        specs=SCENARIOS if not stress else tuple((s,l) for s in (.01,.03,.05) for l in (False,True))
        return [dict(slip=s,screen=l,**simulate(es,days[part],group,models.get(group),margin,s,l)) for s,l in specs]
    validation={}; index={}
    for group in models:
        for margin in MARGINS:
            key=f'{group}:{margin}'
            index[key]=(group,margin)
            cal=scenarios('calibration',group,margin); v=scenarios('validation',group,margin)
            validation[key]=dict(calibration=cal,scenarios=v,calibration_supported=covered and qualifies(cal))
    selected=select_supported(validation)
    results={}
    for part in ('test','extension'):
        results[part]=dict(raw_full=scenarios(part,'raw',.01,True,True),raw_matched=scenarios(part,'raw',.01,True),
                           selected=scenarios(part,*index[selected],True) if selected else dict(trades=0,pnl=0.,reason='No qualified policy'),
                           no_trade=dict(trades=0,pnl=0.))
    return dict(scope='Frozen M34 events; public historical prints and one-second spot bars; no verified orders or depth',
                coverage=coverage,coverage_gate=covered,markouts=diagnostics,models=list(models),resume=resume,
                policies=len(index),selected_policy=selected,validation=validation,results=results)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    quotes=json.load(open('horizon_quotes.json'))
    prior=json.load(open('m34-input/king_late_report.json'))
    trade_cutoff=timestamp(get(BASE+'/historical/cutoff')['trades_created_ts'])
    report=evaluate(prior,rows,quotes,archive_end,cutoff,trade_cutoff,resume_path=os.environ.get('KING_EXECUTION_RESUME') or None)
    Path('king_execution_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    fields=('slip','screen','trades','pnl','roi','ci_low','missing','rejected')
    summary={k:v for k,v in report.items() if k!='validation'}
    summary['validation']={k:dict(calibration_supported=v['calibration_supported'],
        calibration=[{n:s[n] for n in fields} for s in v['calibration']],
        scenarios=[{n:s[n] for n in fields} for s in v['scenarios']]) for k,v in report['validation'].items()}
    print(json.dumps(summary,allow_nan=False))

if __name__=='__main__': main()
