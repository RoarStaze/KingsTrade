"""M36: causal delayed reassessment of frozen opportunities; research only."""
import gzip,json,math,hashlib,os
from pathlib import Path
from collections import Counter
from urllib.parse import urlencode
from urllib.error import HTTPError,URLError
from king_execution import (BASE,SPOT,get,parse_trade,parse_second,pre_features,
                            ResumeWindows,reconstruct,timestamp)
from king_reference import aligned,probability
from information import collect_spot,bars
from horizons import grouped_splits
from integrity import window
from king_value import scan,select
from king_late import qualifies
from residual import EXPECTED_MODEL

DELAYS=(5,15,30,60)
MARGINS=(.01,.03,.05)
MODES=('raw','half','calibrated')
SCENARIOS=((.01,False),(.01,True),(.03,False),(.03,True))

def side_price(r,side):
    return r['p'] if side=='yes' else 1-r['p']

def buy_proxy(trades,side,t):
    # Past aggressor-buy prints only, not the live ask. Exclude the final second.
    eligible=[r for r in trades if r['side']==side and t-5<=r['t']<t-1]
    if not eligible: return None
    last=max(r['t'] for r in eligible)
    same=[r for r in eligible if r['t']==last]
    p=sum(side_price(r,side)*r['qty'] for r in same)/sum(r['qty'] for r in same)
    return p if 0<p<1 else None

def execution_screen(trades,side,t):
    # First subsequent same-side buy print is a price-support diagnostic only.
    eligible=[r for r in trades if r['side']==side and t+1<=r['t']<t+6]
    if not eligible: return None
    first=min(r['t'] for r in eligible)
    return max(side_price(r,side) for r in eligible if r['t']==first)

def updated_probability(a,spot,horizon):
    # Opening-strike additive correction; keep the original causal volatility.
    adjusted=a['strike']*math.exp(a['additive_distance'])+spot-a['spot_close']
    if not math.isfinite(adjusted) or adjusted<=0: raise ValueError('Invalid updated reference')
    return probability(math.log(adjusted/a['strike']),a['sigma'],horizon)

def delayed_event(e,a,seconds,trades,delay):
    if delay not in DELAYS: raise ValueError('Unknown delay')
    t=int(e['observed'])+delay
    h=e['horizon']-delay/60
    if h<1: return None
    # Only bars fully closed by t-1 and trades strictly before t-1.
    p=buy_proxy(trades,e['side'],t)
    if p is None: return None
    f=pre_features(dict(e,observed=t,market=p),seconds,trades)
    if f is None: return None
    last=[r for r in seconds if r['t']==t-2 and r['end']==t-1]
    if len(last)!=1: return None
    yes=updated_probability(a,last[0]['close'],h)
    return dict(e,observed=t,horizon=h,ask=p,market=p,
                probability=yes if e['side']=='yes' else 1-yes,
                original_probability=e['probability'],original_ask=e['ask'],
                delay=delay,features=f)

def split_ranges(lo,hi,width):
    if width<1 or hi<lo: raise ValueError('Invalid interval')
    return [(a,min(hi,a+width-1)) for a in range(lo,hi+1,width)]

def recover_trades(e,cutoff):
    # Retry the 42 missing windows in bounded time slices instead of truncating
    # high-activity markets at the original 20-page whole-window ceiling.
    start=int(e['observed'])-62; stop=int(e['observed'])+66
    out={}
    def page_range(path,lo,hi):
        cursor=''; seen=set(); local={}
        for _ in range(20):
            # Overlap neighboring integer boundaries; filter by event timestamp.
            q=dict(ticker=e['ticker'],min_ts=lo-1,max_ts=hi+1,limit=1000,is_block_trade='false')
            if cursor: q['cursor']=cursor
            payload=get(BASE+path+'?'+urlencode(q))
            for raw in payload['trades']:
                r=parse_trade(raw,e['ticker'])
                if r is None or not lo<=r['t']<hi+1 or not start<=r['t']<stop: continue
                if r['id'] in local and local[r['id']]!=r: raise ValueError('Conflicting trade')
                local[r['id']]=r
            cursor=payload['cursor']
            if not cursor:
                for k,r in local.items():
                    if k in out and out[k]!=r: raise ValueError('Conflicting trade across ranges')
                    out[k]=r
                return
            if cursor in seen: raise ValueError('Repeated cursor')
            seen.add(cursor)
        if hi<=lo: raise ValueError('Incomplete one-second trade interval')
        mid=(lo+hi)//2
        page_range(path,lo,mid); page_range(path,mid+1,hi)
    for lo,hi in split_ranges(start,stop-1,16):
        if lo<cutoff: page_range('/historical/trades',lo,min(hi,math.ceil(cutoff)))
        if hi+1>=cutoff: page_range('/markets/trades',max(lo,math.floor(cutoff)-1),hi)
    return sorted(out.values(),key=lambda r:(r['t'],r['id']))

def seconds_between(lo,hi):
    q=urlencode(dict(symbol='BTCUSDT',interval='1s',startTime=lo*1000,endTime=hi*1000-1,limit=1000))
    raw=get(SPOT+'/klines?'+q)
    out=[parse_second(k) for k in raw]
    if any(r is None for r in out): raise ValueError('Malformed second bar')
    return out

def merge_seconds(a,b):
    d={}
    for r in a+b:
        t=r['t']
        if t in d and r!=d[t]: raise ValueError('Conflicting second bar')
        d[t]=r
    return [d[t] for t in sorted(d)]

def delayed_row(e,settled,screen):
    # Complement is a synthetic neutral opposing price, NOT an observed book.
    # Valuation is clipped toward the candidate side, never reversed.
    side=e['side']; other='no' if side=='yes' else 'yes'
    return dict(ticker=e['ticker'],observed=e['observed'],horizon=e['horizon'],
                settled=settled,outcome=e['won'] if side=='yes' else 1-e['won'],
                target={side:e['ask'],other:1-e['ask']},
                next=None if screen is None else {side+'_worst':screen,other+'_worst':1.})

def design(e):
    def logit(p):
        p=max(.001,min(.999,p)); return math.log(p/(1-p))
    return [logit(e['ask']),logit(e['probability'])-logit(e['ask']),
            logit(e['original_probability']),e['horizon'],e['ask']-e['original_ask']]+e['features']['spot']+e['features']['prints']

def fit_model(events):
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    y=[e['won'] for e,r,orig,origrow in events]
    if len(y)<60 or len({e['observed']//86400 for e,r,orig,origrow in events})<7 or min(sum(y),len(y)-sum(y))<10: return None
    return make_pipeline(StandardScaler(),LogisticRegression(C=.05,max_iter=1000)).fit([design(e) for e,r,o,q in events],y)

def simulate(events,days,mode,model,margin,slip,screen):
    rs=[]; ps=[]
    for d in sorted(days):
        rs.append(dict(ticker='day:'+str(d),observed=d*86400,settled=d*86400,horizon=0,
                       outcome=0,target=dict(yes=.51,no=.51)))
        ps.append(.5)
    for e,r,original,original_row in events:
        if mode=='immediate':
            e,r=original,original_row
        p=e['probability']
        if mode=='half': p=(p+e['ask'])/2
        elif mode=='calibrated': p=float(model.predict_proba([design(e)])[0,1]) if model is not None else e['ask']
        p=max(e['market'],p)
        rs.append(r); ps.append(p if e['side']=='yes' else 1-p)
    s=scan(rs,ps,None,slip,margin,screen)
    return {k:v for k,v in s.items() if k!='entries'}

def evaluate(prior,rows,quotes,spot,archive_end,cutoff,trade_cutoff,cache_path,resume_path=None):
    train,val,test=grouped_splits(rows,archive_end,cutoff)
    boundary=train[int(.7*len(train))]['observed']-240
    parts={'fit':[r for r in train if r['settled']<boundary and r['observed']-240<boundary],
           'calibration':[r for r in train if r['observed']-240>=boundary],
           'validation':val,'test':test,'extension':[r for r in rows if r['observed']>archive_end]}
    keys=[(part,e['ticker'],e['observed']) for part in parts for e in prior['diagnostic'][part]['0.03']['records']]
    cohorts={d:{k:[] for k in parts} for d in DELAYS}
    coverage={}; days={}; full={}
    with ResumeWindows(cache_path,keys) as cache, ResumeWindows(resume_path,keys) as resume, gzip.open('king_dynamic_windows.jsonl.gz','wt',encoding='utf-8') as journal:
        for part,rs in parts.items():
            lookup={r['ticker']:r for r in rs}; days[part]={r['observed']//86400 for r in rs}
            es=prior['diagnostic'][part]['0.03']['records']; counts=Counter(); errors=Counter(); full[part]=[]
            for i,e in enumerate(es):
                r=lookup[e['ticker']]; t=int(e['observed'])
                if t!=int(r['observed'])+480-e['horizon']*60: raise ValueError('Frozen timestamp mismatch')
                w=window(quotes.get(e['ticker'],[]),t)
                q=reconstruct(e,r['settled'],w['next'] if w else None)
                if q['outcome']!=r['outcome']: raise ValueError('Frozen outcome mismatch')
                full[part].append((e,q,e,q))
                key=(part,e['ticker'],e['observed'])
                old=cache.take(key); saved=resume.take(key)
                try:
                    if saved is not None:
                        seconds=saved['seconds']; trades=saved['trades']; counts['resume']+=1
                    elif old is not None:
                        trades=old['trades']; seconds=merge_seconds(old['seconds'],seconds_between(t,t+60))
                        counts['m35_reused']+=1
                    else:
                        trades=recover_trades(e,trade_cutoff); seconds=seconds_between(t-61,t+60)
                        counts['recovered_missing']+=1
                    # Require all seconds covering every delay, not just favorable intervals.
                    if {v['t'] for v in seconds if t-61<=v['t']<t+60 and v['end']==v['t']+1}!=set(range(t-61,t+60)):
                        raise ValueError('Incomplete one-second window')
                    a=aligned(spot,t,int(r['observed'])-420,r['strike'])
                    b=bars(spot,t,1)
                    if a is None or b is None: raise ValueError('Missing reference context')
                    a.update(spot_close=b[-1]['close'],strike=r['strike'])
                    p=probability(a['additive_distance'],a['sigma'],e['horizon'])
                    if abs((p if e['side']=='yes' else 1-p)-e['probability'])>1e-9: raise ValueError('M34 probability reproduction mismatch')
                    journal.write(json.dumps(dict(part=part,ticker=e['ticker'],observed=t,seconds=seconds,trades=trades),allow_nan=False)+'\n'); journal.flush()
                    counts['complete']+=1
                    for d in DELAYS:
                        updated=delayed_event(e,a,seconds,trades,d)
                        if updated is None: continue
                        screen=execution_screen(trades,e['side'],updated['observed'])
                        cohorts[d][part].append((updated,delayed_row(updated,r['settled'],screen),e,q))
                except (HTTPError,URLError,TimeoutError,ValueError,KeyError,TypeError) as exc:
                    errors[type(exc).__name__+':'+str(exc)[:160]]+=1
                    if isinstance(exc,HTTPError) and exc.code in (403,418,451):
                        raise RuntimeError('Public data inaccessible; collection stopped') from exc
                if (i+1)%25==0 or i+1==len(es): print(f'{part}: {i+1}/{len(es)} complete={counts["complete"]} recovered={counts["recovered_missing"]}',flush=True)
            coverage[part]=dict(events=len(es),**dict(counts),fraction=counts['complete']/len(es) if es else 0.,
                                eligible_by_delay={str(d):len(cohorts[d][part]) for d in DELAYS},errors=dict(errors))
        cache.finish(); resume.finish()
    covered=all(coverage[k]['fraction']>=.8 for k in ('fit','calibration','validation','test'))
    models={d:fit_model(cohorts[d]['fit']) for d in DELAYS}
    def scenarios(part,d,mode,margin,stress=False,all_events=False):
        es=full[part] if all_events else cohorts[d][part]
        specs=SCENARIOS if not stress else tuple((s,l) for s in (.01,.03,.05) for l in (False,True))
        return [dict(slip=s,screen=l,**simulate(es,days[part],mode,models[d],margin,s,l)) for s,l in specs]
    validation={}; eligible={}; index={}
    for d in DELAYS:
        for mode in MODES:
            if mode=='calibrated' and models[d] is None: continue
            for margin in MARGINS:
                key=f'{d}:{mode}:{margin}'; index[key]=(d,mode,margin)
                cal=scenarios('calibration',*index[key]); val=scenarios('validation',*index[key])
                support=covered and qualifies(cal)
                validation[key]=dict(calibration=cal,scenarios=val,calibration_supported=support)
                if support: eligible[key]=dict(scenarios=val)
    selected=select(eligible)
    results={}
    for part in ('test','extension'):
        # Prespecified 15s raw diagnostic; all other test policies remain unexamined
        # unless selected using calibration and validation only.
        results[part]=dict(immediate_full=scenarios(part,15,'immediate',.01,True,True),
            immediate_matched=scenarios(part,15,'immediate',.01,True),
            primary_15s=scenarios(part,15,'raw',.01,True),
            selected=scenarios(part,*index[selected],True) if selected else dict(trades=0,pnl=0.,reason='No qualifying policy'),
            selected_immediate_matched=scenarios(part,index[selected][0],'immediate',index[selected][2],True) if selected else None,
            no_trade=dict(trades=0,pnl=0.))
    return dict(scope='Delayed settlement value reassessment; historical buy prints are cost proxies, not executable asks or fills',
                coverage=coverage,coverage_gate=covered,models_available={str(d):models[d] is not None for d in DELAYS},
                policies=len(index),calibration_supported=len(eligible),selected_policy=selected,
                fixed_primary='15:raw:0.01',validation=validation,results=results)

def main():
    import joblib
    with open('frozen_model.joblib','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=EXPECTED_MODEL: raise ValueError('Frozen digest mismatch')
    cutoff=joblib.load('frozen_model.joblib')['training_cutoff']
    rows=sorted(json.load(open('synchronized_rows.json')),key=lambda r:r['observed'])
    archive_end=json.load(open('synchronized_report.json'))['archive_end']
    quotes=json.load(open('horizon_quotes.json'))
    prior=json.load(open('m34-input/king_late_report.json'))
    spot=collect_spot(int(rows[0]['observed'])-3600,int(rows[-1]['observed'])+360)
    trade_cutoff=timestamp(get(BASE+'/historical/cutoff')['trades_created_ts'])
    report=evaluate(prior,rows,quotes,spot,archive_end,cutoff,trade_cutoff,
        'm35-input/king_execution_windows.jsonl.gz',os.environ.get('KING_DYNAMIC_RESUME') or None)
    Path('king_dynamic_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    fields=('slip','screen','trades','pnl','roi','ci_low','missing','rejected')
    def short(s): return {k:s[k] for k in fields}
    summary={k:v for k,v in report.items() if k not in ('validation','results')}
    summary['validation']={k:dict(calibration_supported=v['calibration_supported'],
        calibration=[short(s) for s in v['calibration']],scenarios=[short(s) for s in v['scenarios']]) for k,v in report['validation'].items()}
    summary['results']={part:{k:[short(s) for s in v] if isinstance(v,list) else v for k,v in data.items()} for part,data in report['results'].items()}
    print(json.dumps(summary,allow_nan=False))

if __name__=='__main__': main()
