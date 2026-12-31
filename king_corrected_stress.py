"""M85: frozen corrected four-minute cost-only sensitivity research."""
import argparse,hashlib,json
from pathlib import Path
from king_paired_calibration import run as m83,positive_supported,correction,adjusted
from king_paired_calendar import run as m84,ALT_FIT,ALT_CAL,ALT_BLOCKS
from king_paired_joint import parse
from king_paired_walkforward import eligible,ts
from king_checkpoint_replay import SOURCE_SHA
from king_quote_calibration import checked
from king_pooled_joint import fit_fixed
from king_joint_depth import probabilities
from king_paired_attribution import tape,totals
from king_paired_stress import stress

def verify_digests(p,q):
    if hashlib.sha256(p.read_bytes()).hexdigest()!='3ffd599a2059bc419df7d21d22d779af1b733c764048581afc0b45feb5b7505f' or hashlib.sha256(q.read_bytes()).hexdigest()!='afca5d1d9e02eba5e549287a9b3bc4872e4d4b8ed02c50fbce25d93cc88c538e':raise ValueError('Prior report digest mismatch')

def reconcile(t,orig):
    if (t['intents']!=orig['intents'] or t['supported']!=orig['supported'] or t['wins']!=orig['wins'] or round(t['net'],4)!=orig['pnl'] or round(t['modeled_expected'],4)!=orig['expected'] or round(t['spent'],4)!=orig['spent']):raise ValueError('Tape mismatch')

def run(root,p,q):
    verify_digests(p,q)
    r83=json.loads(p.read_text());r84=json.loads(q.read_text())
    if json.loads(json.dumps(m83(root)))!=r83 or json.loads(json.dumps(m84(root,p)))!=r84:raise ValueError('Prior report reproduction mismatch')
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    items=[parse(v) for day in d['days'].values() for v in day['data']]
    if len(items)!=1892 or len({x[0] for x in items})!=1892 or len({x[2][0]['close'] for x in items})!=1892:raise ValueError('Unexpected paired universe')
    pairs=[p for _,_,p in sorted(items,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Frozen corrected four-minute cost-only stress on overlapping reused support proxy; no actual fills/orders.',calendars={},no_trade=dict(pnl=0.,trades=0),authorizes_orders=False,authorizes_promotion=False)
    for name,fit_cut,cal_cut,blocks,ref in (('original','2026-07-08','2026-07-12',(('2026-07-12','2026-07-16'),('2026-07-16','2026-07-21')),r83),('alternate',ALT_FIT,ALT_CAL,ALT_BLOCKS,r84)):
        a,b=ts(fit_cut),ts(cal_cut);train=[x for x in pairs if eligible(x,a)];cal=[x for x in pairs if a<=x[0]['close']<b and eligible(x,b)]
        m=fit_fixed([x[1] for x in train]);shift=correction(positive_supported(probabilities([x[1] for x in cal],m)))
        if shift!=ref['intercept']:raise ValueError('Frozen shift mismatch')
        out['calendars'][name]={}
        for lo,hi in blocks:
            p1=[x for x in pairs if ts(lo)<=x[0]['close']<ts(hi)];r=probabilities([x[1] for x in p1],m);c=adjusted(r,shift);block={}
            for key,scored in (('baseline',r),('corrected',c)):
                rs=tape(scored);t=totals(rs);orig=ref['blocks'][lo]['results'][key]
                reconcile(t,orig)
                block[key]=stress(p1,[dict(x,day=int(x['observed']//86400)) for x in rs])
            out['calendars'][name][lo]=block
            print(name,lo,{k:{c:round(v['net'],4) for c,v in st.items()} for k,st in block.items()},flush=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive-root','m83-report','m84-report','output'):p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(Path(__file__).resolve().parent) or out.exists():raise ValueError('Use a new private external output path')
    report=run(a.archive_root,a.m83_report,a.m84_report)
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=='__main__':main()
