"""M55: fixed M54 480s research replay on two later, observed historical cohorts.

No new data collection, no new fit after the July lock and no actual order,
fill, promotion or claim of a fresh independent test.
"""
import argparse
import hashlib
import json
from pathlib import Path
from king_checkpoint_replay import replay_single, SOURCE_SHA

M54_SHA='d0319217d62f0d4e82d47fb2d6f9a510d455e1ca0594e99b1b47438f28a327f6'
JULY_SHA='587f9c92b1845f92aeabc521b1e70d2e96d99135c9c117e973a5a9cc8a38d573'
SEPT_SHA='b8556b4c983b4567130b25de74d715e5e4a909d9df6032e283bd02cc08f4f332'
FIXED='ridge_interaction'


def checked(path,sha):
    path=Path(path)
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=sha: raise ValueError('Archive or report digest mismatch')
    return json.loads(path.read_text())


def run(prior,m54_report,july,sept):
    from kalshi_edge.bootstrap import public_btc_horizons as h, public_btc480_july_replication as j, public_btc480_sept_replication as s
    old=checked(prior,SOURCE_SHA)
    if old['policy']!=h.POLICY: raise ValueError('Prior policy mismatch')
    pairs=[]
    for _,record in sorted(old['days'].items()):
        for pair in record['data']:
            a,b=map(h.decode_row,pair); h.validate_pair(a[0],b[0]); pairs.append((a,b))
    pairs.sort(key=lambda p:p[0][0].close)
    if len(pairs)!=1892 or len({p[0][0].ticker for p in pairs})!=1892: raise ValueError('Unexpected prior pairs')
    models,extras,sizes,_,choices=h.fit([p for p in pairs if p[0][0].close<h.TEST])
    if sizes!={'train':940,'calibration':190,'gate':190} or h.canonical(choices)!=h.canonical(old['gate']['choices']): raise ValueError('Original #511 fit/gate mismatch')
    history=[p[0] for p in pairs if p[0][0].close>=h.TEST]
    x,extra=extras['480']; x.update({a[0].ticker:extra(a) for a in history}); baseline=replay_single(history,models['480']([a[0] for a in history])[FIXED])
    reference=checked(m54_report,M54_SHA)['previously_observed_test'][FIXED]['480']
    if baseline!=reference: raise ValueError('M54 fixed comparison did not reproduce')
    result=dict(scope=__doc__.strip(),baseline_reproduced=baseline,prior_fit_sizes=sizes,results={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for path,sha,mod,count,label in ((july,JULY_SHA,j,1030,'July21–31'),(sept,SEPT_SHA,s,759,'September23–30')):
        bundle=checked(path,sha)
        if bundle['policy']!=mod.POLICY: raise ValueError('Unexpected later archive policy')
        rows=[]
        for _,day in sorted(bundle['days'].items()):
            for item in day['data']:
                row=h.decode_row(item); mod.validate(row[0]); rows.append(row)
        rows.sort(key=lambda a:a[0].close)
        if len(rows)!=count or len({a[0].ticker for a in rows})!=count: raise ValueError('Unexpected or duplicate later rows')
        if rows[0][0].close<=history[-1][0].close: raise ValueError('Nonlater cohort')
        x.update({a[0].ticker:extra(a) for a in rows}); pred=models['480']([a[0] for a in rows])
        result['results'][label]=dict(source_sha=sha,models={k:replay_single(rows,pred[k]) for k in ('fresh_trade_vwap',FIXED)})
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('prior','m54-report','july','sept','output'): p.add_argument('--'+name,required=True,type=Path)
    args=p.parse_args(); out=args.output.resolve(); repo=Path(__file__).resolve().parent
    if out.is_relative_to(repo) or out.exists(): raise ValueError('Use a new private external output path')
    result=run(args.prior,args.m54_report,args.july,args.sept)
    with out.open('x') as f: json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=='__main__': main()
