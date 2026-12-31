"""M141: fixed arithmetic friction diagnostic, no refit or execution."""
import argparse,json,math
from pathlib import Path
from king_quote_calibration import checked
PRIOR_SHA='0063176dd14164890008acf8397df643a115fe1da78fcc14d6415e0c2db91b64'
BLOCKS=('aug','sep','nov')
FEES=('cent','centicent')
MODELS=('base','external')
ALTS=('factorized','joint')

def stress(net,qty):
    if not all(math.isfinite(v) for v in (net,qty)) or qty<0:raise ValueError('Invalid recorded outcome')
    return dict(net=net,supported_quantity=qty,additional_cost={f'{c:.2f}':round(net-c*qty,8) for c in (.01,.03,.05)},
                break_even_per_unit=net/qty if net>0 and qty>0 else None)

def run(d):
    if set(d['later'])!=set(BLOCKS):raise ValueError('Unexpected disjoint block universe')
    out=dict(scope='Fixed arithmetic friction on earlier historical support simulation; no fit, actual fills, or order action.',prior_sha=PRIOR_SHA,blocks={},aggregate={},authorizes_orders=False,authorizes_promotion=False)
    for fee in FEES:
        out['aggregate'][fee]={}
        for k in MODELS:
            rr={}
            for alt in ALTS:
                net=qty=largest=0.
                for tag in BLOCKS:
                    v=d['later'][tag][fee]['results'][k][alt]
                    r=v['replay'];m=v['concentration']
                    if round(m['quantity'],5)!=r['supported_quantity'] or round(m['pnl'],5)!=r['pnl']:
                        raise ValueError('Recorded tape mismatch')
                    z=stress(r['pnl'],r['supported_quantity']);z['net_without_biggest_win']=m['net_without_biggest_win']
                    out['blocks'].setdefault(tag,{}).setdefault(fee,{}).setdefault(k,{})[alt]=z
                    net+=r['pnl'];qty+=r['supported_quantity'];largest=max(largest,m['biggest_win'])
                rr[alt]=dict(stress(round(net,8),round(qty,8)),net_without_biggest_win=round(net-largest,8))
            out['aggregate'][fee][k]=rr
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prior-report',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private external report required')
    r=run(checked(a.prior_report,PRIOR_SHA))
    with out.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
if __name__=='__main__':main()
