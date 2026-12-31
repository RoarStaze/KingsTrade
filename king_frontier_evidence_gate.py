"""M179: prior-only diagnostic evidence for fixed edge bands, not trading policy."""
import argparse,json,math
from collections import defaultdict
from pathlib import Path
from scipy.special import expit
from king_monotone_price import load,BLOCKS,sigmoid
from king_reverse_factorization import market_example,fit_reverse
from king_broad_reverse import predict_with_prior
from king_debit_cap import FEE,resized,replay
from king_quote_calibration import checked
from king_aug_micro_context import eligible_single
from king_paired_walkforward import ts
from king_market_intercept import fit_intercept
from king_value_frontier import maximum,band,metrics,BANDS,NAMES,describe
from king_broad_anchor import canonical_scores
FRONTIER_SHA='f4a49dc55109bfadad67fe119ded5d5bd32f58bc0bb1b0e7438890ccfad885ff'
PRIOR_SHA='8991a2014eb94e664f6f5aeb55a89d6c21ce9d84b61a1857a300d13c0939e984'

def qualify(history,cut,name):
    r=[v for v in history if v['receipt']<cut-1800 and band(v['edge'])==name]
    m=metrics(r);blocks=defaultdict(float);days=defaultdict(float)
    for q in r:
        blocks[q['block']]+=q['net'];days[q['day']]+=q['net']
    net=m['sum_hypothetical_net'];largest=max([0.]+[q['net'] for q in r]);day=max([0.]+list(days.values()))
    ci=m['day_cluster_interval'];lower=ci['net_per_proposal'][0] if ci is not None else None
    tests=dict(min_supported=m['supported_prints']>=30,min_days=m['days']>=14,prior_blocks=sum(v>0 for v in blocks.values())>=2 and all(v>=0 for v in blocks.values()),
               remove_largest=net-largest>0,remove_best_day=net-day>0,lower_bound=lower is not None and lower>0)
    return dict(qualified=all(tests.values()),tests=tests,prior_proposals=m['proposals'],prior_supports=m['supported_prints'],prior_days=m['days'],prior_net=net,net_without_largest=net-largest,
                net_without_best_day=net-day,prior_block_net=dict(blocks),lower_net_per_proposal=lower)

def annotated(pred,tag):
    out=[]
    for row in pred:
        z=maximum([row])
        if z:out.append(dict(z[0],receipt=row['receipt'],block=tag))
    return out

def run(root,prior,frontier):
    rows,ev,cov=load(root)
    if cov!=prior['archive_coverage'] or cov!=frontier['archive_coverage']:raise ValueError('M174 archive mismatch')
    history={f:{k:[] for k in NAMES} for f in FEE};allpred={f:{k:[] for k in NAMES} for f in FEE};qualified={f:{k:[] for k in NAMES} for f in FEE}
    rr={fee:[resized(p,ev[p['close']],fee) for p in rows] for fee in FEE}
    out=dict(scope='Earlier-only dual-fee edge-band evidence diagnostic on reused historical print-support proxies. No strategy margin changes, actual orders, or promotion.',prior_sha=PRIOR_SHA,frontier_sha=FRONTIER_SHA,blocks={},continuous={},authorizes_orders=False,authorizes_promotion=False)
    for tag,lo,hi in BLOCKS:
        a,b=ts(lo),ts(hi)
        if tag not in prior['blocks'] or tag not in frontier['blocks']:continue
        eligible={};detail={}
        for k in NAMES:
            detail[k]={}
            for name in BANDS[1:]:
                q={fee:qualify(history[fee][k],a,name) for fee in FEE};detail[k][name]=dict(passes_both=all(v['qualified'] for v in q.values()),fee_routes=q)
            eligible[k]={name for name,v in detail[k].items() if v['passes_both']}
        block=dict(gate=detail,results={});out['blocks'][tag]=block
        for fee in FEE:
            r=rr[fee];tr=[p for p in r if p['options'] and eligible_single(p,a)];ta=[p for p in r if a<=p['close']<b];m=fit_reverse(tr,8)
            if m is None:raise ValueError('M172 earlier support mismatch')
            x,y=zip(*(market_example(p,8) for p in tr));b0=fit_intercept([v[0] for v in x],y);n,_,w,l=m
            pred=dict(raw_reverse=predict_with_prior(ta,n,w,l,lambda z:sigmoid(z[0])),intercept=predict_with_prior(ta,n,w,l,lambda z:float(expit(z[0]+b0))))
            ref=prior['blocks'][tag][fee];fref=frontier['blocks'][tag][fee]
            block['results'][fee]={}
            for k in NAMES:
                if json.loads(json.dumps(replay(pred[k])))!=ref['results'][k]['replay'] or canonical_scores(pred[k])!=ref['forecast']['scores'][k]:raise ValueError('M172 exact comparator mismatch')
                if describe(pred[k])!=fref[k]:raise ValueError('M174 exact edge-band mismatch')
                v=annotated(pred[k],tag);chosen=[q for q in v if band(q['edge']) in eligible[k]]
                qualified[fee][k].extend(chosen);history[fee][k].extend(v);allpred[fee][k].extend(pred[k]);block['results'][fee][k]=metrics(chosen)
        print(tag,{k:sorted(v) for k,v in eligible.items()},flush=True)
    for fee in FEE:
        out['continuous'][fee]={}
        for k in NAMES:
            if json.loads(json.dumps(replay(allpred[fee][k])))!=prior['continuous'][fee]['results'][k]['replay'] or describe(allpred[fee][k])!=frontier['continuous'][fee][k]:raise ValueError('M174 continuous exact mismatch')
            out['continuous'][fee][k]=metrics(qualified[fee][k])
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive-root','prior-report','frontier-report','output'):p.add_argument('--'+k,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.archive_root,checked(a.prior_report,PRIOR_SHA),checked(a.frontier_report,FRONTIER_SHA))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
