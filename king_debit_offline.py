"""M94: guarded offline scoring of the M93 four-minute research lock."""
import argparse,hashlib,json,math,time,random
from collections import defaultdict
from datetime import datetime,timezone
from decimal import Decimal as D
from pathlib import Path
from zoneinfo import ZoneInfo
from king_debit_lock import START,END,SCORE,canonical,predict_packed,validate_calendar
from king_paired_walkforward import ts
from king_fresh_depth import fresh_design
from king_joint_depth import side_features,quality,diagnostic
from king_paired_calibration import adjusted
from king_debit_cap import size_for_price,replay
from king_size_aware import debit
from king_corrected_size import screen

MANIFEST_SHA='1e30baa9c37aecdb30e2a8b692b6939709399a46fe2f1d3b2dae582ec574920a'
LOCK_SHA='c0234fe8987608c43fd285c98c438e59f0fbb6df34af6feb40465069e70ce8e6'

def read_checked(p,sha):
    raw=Path(p).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('Private input digest mismatch')
    return json.loads(raw)

def validate_score_time(now):
    validate_calendar(START,END,SCORE)
    if not math.isfinite(now) or now<ts(SCORE):raise ValueError('Prospective scoring window not complete')

def ticker_for(close):
    if not math.isfinite(close) or close%900:raise ValueError('Invalid quarter-hour close')
    local=datetime.fromtimestamp(close,timezone.utc).astimezone(ZoneInfo('America/New_York'))
    months=('JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC')
    return f'KXBTC15M-{local.year%100:02d}{months[local.month-1]}{local.day:02d}{local.hour:02d}{local.minute:02d}-{local.minute:02d}'

def private_digest(s):
    return isinstance(s,str) and len(s)==64 and all(c in '0123456789abcdef' for c in s)

def print_window(rows,t,kind,available):
    if kind not in ('pre','post') or not math.isfinite(t) or not math.isfinite(available):raise ValueError('Invalid print window')
    seen=set();latest={};post={'yes':defaultdict(D),'no':defaultdict(D)};pre=[]
    for r in rows:
        if set(r)!={'id','side','yes','no','qty','event','received','block'}:raise ValueError('Invalid trade schema')
        k=r['id'];side=r['side'];p=D(str(r['yes']));n=D(str(r['no']));q=D(str(r['qty']));e=r['event'];recv=r['received']
        if (not isinstance(k,str) or not k or k in seen or side not in ('yes','no') or r['block'] is not False
            or not all(x.is_finite() for x in (p,n,q)) or not 0<p<1 or p+n!=1 or q<=0
            or not all(math.isfinite(x) for x in (e,recv)) or not e<=recv<=available
            or (kind=='pre' and not t-15<=e<t) or (kind=='post' and not t+1<=e<t+5)):
            raise ValueError('Invalid, duplicate, unavailable or out-of-window print')
        seen.add(k);price=p if side=='yes' else n
        if kind=='post':post[side][price]+=q
        else:
            pre.append((e,k,float(p),float(q),1 if side=='yes' else -1))
            if e>=t-5 and (side not in latest or (e,k)>latest[side][:2]):latest[side]=(e,k,price)
    if kind=='post':return {k:[[str(p),str(q)] for p,q in sorted(v.items())] for k,v in post.items()}
    pre.sort(key=lambda x:(x[0],x[2],x[3],x[4]))
    recent=[r for r in pre if r[0]>=t-5]
    if not recent:raise ValueError('No fresh predecision print anchor')
    vol=sum(r[3] for r in pre)
    return dict(last={k:str(v[2]) for k,v in latest.items()},p=sum(r[2]*r[3] for r in recent)/sum(r[3] for r in recent),
        imbalance=sum(r[3]*r[4] for r in pre)/vol,logvol=math.log1p(vol),delta=pre[-1][2]-pre[0][2],age=t-pre[-1][0])

def observation_options(r,kind,model):
    expected={'ticker','close','checkpoint','sealed_at','feature_available_at','quote_end','btc_end','btc_available_at','provenance_sha256','p','stale','sigma','market','full','pre_prints'}
    if set(r)!=expected:raise ValueError('Unexpected observation schema')
    c,t=r['close'],r['checkpoint'];seal=r['sealed_at']
    if (not all(math.isfinite(r[k]) for k in ('close','checkpoint','sealed_at','feature_available_at','quote_end','btc_end','btc_available_at'))
        or not ts(START)<=c<ts(END) or c-t!=240 or r['ticker']!=ticker_for(c)
        or not t<=seal<t+1 or not r['feature_available_at']<=seal or r['quote_end']!=t-60
        or not t-1<=r['btc_end']<t or not r['btc_end']<=r['btc_available_at']<=seal or not private_digest(r['provenance_sha256'])):
        raise ValueError('Invalid, unsealed, unavailable or protected observation')
    ev=print_window(r['pre_prints'],t,'pre',seal);base=fresh_design(r,r['stale']);f=r['full'];sigma=r['sigma']
    if not math.isfinite(sigma) or sigma<0 or not math.isclose(sigma,f[15],rel_tol=1e-8,abs_tol=1e-12):raise ValueError('Invalid BTC volatility')
    checks=((ev['p'],r['p']),(ev['imbalance'],f[7]),(ev['logvol'],f[8]),(ev['delta'],f[10]),(ev['age'],f[12]))
    if any(not math.isclose(x,y,rel_tol=1e-8,abs_tol=1e-8) for x,y in checks):raise ValueError('Preprint feature mismatch')
    opts=[]
    for side,last in ev['last'].items():
        o=side_features(base,[0.]*4,f[14]*math.sqrt(2),sigma,f[8],f[12],side,float(last))
        if not o:continue
        q=size_for_price(o['price'],kind)
        if not q:continue
        d=debit(o['price'],kind,q);cost=float(d/q)
        if not 0<cost<1:continue
        x=list(o['x'][:8]);x[5]=cost
        opts.append(dict(side=side,price=o['price'],cost=cost,x=x,qty=float(q),debit=float(d),s=predict_packed(model['support'],x),p=predict_packed(model['conditional'],x)))
    return dict(ticker=r['ticker'],close=c,at=t,options=opts)

def verify_lock(manifest_path,lock_path):
    m=read_checked(manifest_path,MANIFEST_SHA);l=read_checked(lock_path,LOCK_SHA)
    if m['private_lock_sha256']!=LOCK_SHA or m['evaluation']!=l['evaluation'] or m['policy']!=l['policy']:raise ValueError('Lock metadata mismatch')
    here=Path(__file__).parent
    for name,sha in l['code_sha256'].items():
        if Path(name).name!=name or hashlib.sha256((here/name).read_bytes()).hexdigest()!=sha:raise ValueError('Frozen source mismatch')
    if hashlib.sha256((here/'king_debit_lock.py').read_bytes()).hexdigest()!=m['lock_builder_sha256']:raise ValueError('Frozen builder mismatch')
    return l

def label_row(row,label):
    if set(label)!={'ticker','close','receipt','y','post_complete','post_available_at','post_prints','provenance_sha256'}:raise ValueError('Unexpected settlement schema')
    c=row['close'];t=row['at']
    if (label['ticker']!=row['ticker'] or label['close']!=c or type(label['y']) is not int or label['y'] not in (0,1)
        or not c<label['receipt']<=ts(SCORE) or not t+5<=label['post_available_at']<=ts(SCORE)
        or label['post_complete'] is not True or not private_digest(label['provenance_sha256'])):
        raise ValueError('Invalid or missing settlement/support evidence')
    post=print_window(label['post_prints'],t,'post',label['post_available_at'])
    ev={'post':post}
    return dict(row,receipt=label['receipt'],options=[dict(o,supported=screen(ev,o['side'],o['price'],D(str(o['qty']))),won=int((o['side']=='yes')==bool(label['y']))) for o in row['options']])

def economic_report(rows):
    r=replay(rows)
    daily=list(r['daily_net'].values());interval=None
    if len(daily)>=5:
        rng=random.Random(94)
        boots=sorted(sum(rng.choices(daily,k=len(daily))) for _ in range(2000))
        interval=dict(low=boots[50],high=boots[1949],days=len(daily),resamples=2000)
    return dict(result=r,quality=quality(rows),diagnostic=diagnostic(rows),day_net_interval=interval,
                additional_cost_only={str(c):round(r['pnl']-c*r['supported_quantity'],5) for c in (0.,.01,.03,.05)})

def evaluate(observations,outcomes,lock):
    if any(set(x)!={'policy','provenance_sha256','rows'} or x['policy']!='KING240_DEBIT10_V1' or not private_digest(x['provenance_sha256']) or not isinstance(x['rows'],list) for x in (observations,outcomes)):
        raise ValueError('Unexpected private evidence envelope')
    obs=observations['rows'];labels=outcomes['rows']
    by_obs={r['ticker']:r for r in obs};by_label={r['ticker']:r for r in labels}
    if len(obs)!=len(by_obs) or len(labels)!=len(by_label) or set(by_obs)!=set(by_label) or not obs:raise ValueError('Missing or duplicate normalized market rows')
    if len({r['close'] for r in obs})!=len(obs) or len(obs)>480:raise ValueError('Invalid market universe')
    result=dict(scope='Frozen historical four-minute paper proxy only; no actual acquisition, orders or promotion.',coverage=dict(matched=len(obs),expected=480,days=len({int(r['close']//86400) for r in obs})),routes={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    if result['coverage']['matched']<450 or result['coverage']['days']!=5:raise ValueError('Insufficient locked market/day coverage')
    for kind,route in lock['routes'].items():
        rows=sorted([label_row(observation_options(o,kind,route['models']),by_label[o['ticker']]) for o in obs],key=lambda r:r['close'])
        rt=dict(baseline=economic_report(rows))
        if route['correction'] is not None:
            c=adjusted(rows,route['correction']);rt['corrected']=economic_report(c)
        else:rt['corrected']=dict(status='INSUFFICIENT_PRIOR_CALIBRATION',result=dict(pnl=0.,supported=0))
        result['routes'][kind]=rt
    primary=result['routes']['centicent']['corrected']['result']
    result['primary_research_gate']=bool(primary['supported']>=30 and primary['pnl']>0)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('private-lock','observations','outcomes','output'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--observations-sha256',required=True);p.add_argument('--outcomes-sha256',required=True)
    p.add_argument('--source-authorization-verified',action='store_true');p.add_argument('--independent-capture-verified',action='store_true')
    a=p.parse_args()
    validate_score_time(time.time())
    if not a.source_authorization_verified or not a.independent_capture_verified:raise ValueError('External source rights and independent capture verification required before reading data')
    out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external report path')
    l=verify_lock(Path(__file__).parent/'experiments/king240_debit10_20270125.json',a.private_lock)
    report=evaluate(read_checked(a.observations,a.observations_sha256),read_checked(a.outcomes,a.outcomes_sha256),l)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
