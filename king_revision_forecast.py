"""M204 offline unconditional settlement scoring on paired snapshots."""
import argparse,json
from pathlib import Path
from king_quote_calibration import checked
from king_checkpoint_revision import index_revisions,parse,SOURCE_SHA
from king_paired_walkforward import eligible,days,ts
from king_unconditional_anchor import fit_anchor,anchor_predict
from king_monotone_price import sigmoid
from king_source_direction import scores
from king_coinflip_diagnostic import paired_bootstrap
NAMES=('fresh_raw','coherent_raw','current_offset','revision_offset')

def design(features,use_revision):
    side='yes' if 'yes' in features else 'no'
    sign=1 if side=='yes' else -1
    z,v,g,_,dz,dv,dg=features[side]
    return [sign*z,sign*(v-z),sign*g,*([sign*dz,sign*dv,sign*dg] if use_revision else [0.,0.,0.])]

def label(row):
    values=set()
    for o in row['options']:
        if o['side'] not in ('yes','no') or type(o['won']) is not int or o['won'] not in (0,1):
            raise ValueError('Invalid settlement label')
        values.add(o['won'] if o['side']=='yes' else 1-o['won'])
    if len(values)!=1:raise ValueError('Missing or inconsistent market settlement')
    return values.pop()

def run(root):
    d=checked(root/'KalshiEdge_BTC_Horizons_Normalized_20260701_20260720.json',SOURCE_SHA)
    if d['policy']!='BTC_MATCHED_480_240_JULY_V1':raise ValueError('Unexpected policy')
    pairs=[parse(v) for day in d['days'].values() for v in day['data']]
    if len(pairs)!=1892 or len({x[0] for x in pairs})!=1892 or len({x[2][0]['close'] for x in pairs})!=1892:
        raise ValueError('Unexpected paired universe')
    index=index_revisions(pairs)
    matched=[p for _,_,p in sorted(pairs,key=lambda x:x[2][0]['close']) if all(r['options'] for r in p)]
    out=dict(scope='Historical unconditional classification, one per market. No support selection, economic evidence, independent test, or live orders.',
             source_sha=SOURCE_SHA,coverage={},days={},authorizes_orders=False,authorizes_promotion=False)
    y_all=[];t_all=[];p_all={k:[] for k in NAMES}
    for day in range(8,21):
        lo=f'2026-07-{day:02d}';t=ts(lo)
        train=[p[1] for p in matched if eligible(p,t)]
        target=[p[1] for p in matched if t<=p[0]['close']<t+86400]
        if len(train)<500 or days([p for p in matched if eligible(p,t)])<7:
            raise ValueError('Insufficient earlier coverage')
        y=[label(r) for r in target];yt=[label(r) for r in train]
        p={}
        for k,use in (('current_offset',False),('revision_offset',True)):
            m=fit_anchor([design(index[r['close']],use) for r in train],yt)
            if m is None:raise ValueError('Earlier offset fit failed')
            p[k]=[anchor_predict(design(index[r['close']],use),m) for r in target]
        x=[design(index[r['close']],False) for r in target]
        p['coherent_raw']=[sigmoid(v[0]) for v in x]
        p['fresh_raw']=[sigmoid(v[0]+v[1]) for v in x]
        out['coverage'][lo]=dict(train=len(train),target=len(target))
        out['days'][lo]={k:scores(y,p[k]) for k in NAMES}
        y_all.extend(y);t_all.extend([int(r['close']//86400) for r in target])
        for k in NAMES:p_all[k].extend(p[k])
    if len(y_all)!=1226:raise ValueError('M203 target universe mismatch')
    out['scores']={k:scores(y_all,p_all[k]) for k in NAMES}
    out['paired']={k:paired_bootstrap(y_all,p_all[k],p_all['fresh_raw'],t_all) for k in NAMES if k!='fresh_raw'}
    out['revision_vs_current']=paired_bootstrap(y_all,p_all['revision_offset'],p_all['current_offset'],t_all)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive-root',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
