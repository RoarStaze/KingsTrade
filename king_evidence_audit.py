"""M206: audit reused historical replay evidence by family, not a selection gate."""
import argparse,json,math,hashlib
from pathlib import Path
from collections import defaultdict
REPORTS={
    "m104_verified.json": "5fdf0da40baa8b648d3b7d242a5de257005c2f4bc7a3c141c1c84af82e454462",
    "m108_verified.json": "2d2b2664f86040afcf8922c6aace246f94c1cedb8ca63d3c9c33168b9f3f9abb",
    "m137_verified.json": "7babf4b99891bc8c01c77a67c4f50b051eb1a0687464fdbd40bd06bdb544c963",
    "m138_verified.json": "c688e416866bef5376f76513b474351a3564adebbf3138b669b5b5a3664b65a3",
    "m178_verified.json": "1ff98cae2480a756a2b25724fa01d07b1b76e909731d0ac0d241600a1f377acd",
    "m179_verified.json": "dbbeff06af752fa0837b7a62bcab864cd6d51bda673e981d8642a0bdf93d0505",
    "m180_verified.json": "3a3dd5c2bb9f8280165beab49d74b773726627af242d448c9b2e297453e731fb",
    "m181_verified.json": "1fb69abf532f9cb5085ea2ab2b0c92b7756f0232c4d84b1a56e6c449ed185f8c",
    "m182_verified.json": "8ec27d4d401e2fac07abc1d90ccee870ab257baa7c402624b2d8bd371ec2ef9f",
    "m183_verified.json": "97ae9554bfd8bfe76885cd3bc6afc1b26a2b15d80a3addcf578273712a850c3c",
    "m185_verified.json": "47aa0a4fd4626ae29db61e135846dbcf9782897c6d47917f358d1fc114a82e64",
    "m186_verified.json": "725d208281203528c143fa821aeb8a47bbfa90dc2f17d70c356a1e2675aa075e",
    "m187_verified.json": "537eed0fe823d572a4808f56049898d7f92f893be5365f2c5fa4d25fa8027fbf",
    "m188_verified.json": "07187d90810d0535274e953ba49ea79e5057b3429422194168901c85fc1e49cc",
    "m189_verified.json": "ae5539925055944939a8a70c02a70277344482dac4ac520de224fab4a472f2a9",
    "m190_verified.json": "eb7e0435e388345e4f2ffa81d7c175f7b041ef463884902e8c56909cb768c8c8",
    "m191_verified.json": "7a3fcbdcdf324e066997070295dc17807366a718f7a950f63049a2003c5049fb",
    "m192_verified.json": "c2afe97eb96df16640d71fc0abd59b959d819bf9a5f700102ad6de2eb950fdcb",
    "m193_verified.json": "63b4e223c4b37541771e1b21e3a7e367308327f19fd5e9403deeaf669f283d6d",
    "m194_verified.json": "93b8744e20aef841714dd7a69c67d57f9ee67838c36b230046febe721d48cf8f",
    "m195_verified.json": "3580f269bc1156809c464c7dc251dfd4381078877e1750de0a3505243bd44adc",
    "m196_verified.json": "c70fa7e1ccce54b2f5367998627bba4db8512bc8bc2bf102a38463ab8143f83c",
    "m197_verified.json": "e72dc27bf87c41e071f137b8a011450579d5c01e4db26160ce8820b97c8699ae",
    "m198_verified.json": "77d9544d0eea47b000eb3ba0ca69ce49ab88f6b0700e23188d4021bba301ab42",
    "m199_verified.json": "1c9c4604e3c2dd647218741eb21abba95940d1c95a15922cb957350afd9a63f8",
    "m200_verified.json": "44198eaeab0965b4fee5233aac4843a15c8756775b4dae134823fb7cc565d064",
    "m201_verified.json": "abd77ea1659ad5c8a42483f2062eb1a359f2ff86b51bd672297ac085b240bf50",
    "m202_verified.json": "abd8825cba99095fc64ed61d07e3b848171a2ad238ced6aec56ba6464e803705",
    "m203_verified.json": "9319330d456da7fbb798405d116a71fae7dbada687454031d3a510c4f27afcdc",
    "m204_verified.json": "2c04f39da07549a702891e711d2f33c67d6706b39b28454d831a6d4fd869b737",
    "m205_verified.json": "30768dcafcf3b808d4146701b1620d292bd19ff2fb5ba3cdac95a5ee91be94e8"
}
FEES=('cent','centicent')
# (milestone, family, common path after fee, new variants); copies of prior controls excluded.
SPECS=(
 (108,'timing',('results',),('480','240','first')),
 (137,'price_calibration',('continuous','results'),('raw_market','logistic_market','isotonic_market')),
 (138,'price_calibration',('continuous','results'),('raw_reverse','price_reverse','full_reverse')),
 (178,'price_calibration',('continuous','results'),('price_band',)),
 (181,'external_context',('continuous','results'),('eth_logit','eth_diff')),
 (182,'own_print_flow',('continuous','results'),('flow15','flow60')),
 (183,'own_print_flow',('continuous','results'),('momentum15','momentum60','acceleration')),
 (185,'own_print_flow',('continuous','results'),('vwap15','vwap60')),
 (186,'support_model',('continuous','results'),('volume60','dispersion60')),
 (188,'economic_weights',('continuous','results'),('quantity','quantity_squared')),
 (189,'economic_weights',('fees','results'),('quantity','quantity_squared')),
 (190,'economic_weights',('continuous','results'),('anchor','anchor_quantity','anchor_quantity_squared')),
 (191,'economic_weights',('fees','continuous','results'),('quantity','quantity_squared')),
 (192,'timing',('fees','mixed'),('quantity/first','quantity_squared/first')),
 (193,'timing',('fees','mixed'),('quantity/first','quantity_squared/first')),
 (194,'regime_experts',('continuous','results'),('mean','median','lower_quartile')),
 (195,'regime_experts',('continuous','results'),('equal_month_anchor','robust_month_anchor')),
 (196,'regime_experts',('fees','continuous','results'),('mean','median','lower_quartile')),
 (197,'regime_experts',('fees','continuous','results'),('equal_day_anchor','robust_day_anchor')),
 (198,'regime_experts',('fees','continuous','results'),('shrunk_mean','shrunk_median','shrunk_lower_quartile')),
 (199,'regime_experts',('fees','continuous','results'),('mean','median','lower_quartile')),
 (200,'price_calibration',('broad480','continuous','results'),('last_raw','last_anchor')),
 (200,'price_calibration',('late240','results'),('last_raw','last_anchor')),
 (201,'price_calibration',('broad480','continuous','results'),('last_intercept','last_disagreement')),
 (201,'price_calibration',('late240','results'),('last_intercept','last_disagreement')),
 (202,'price_calibration',('broad480','continuous','results'),('coherent_raw','coherent_anchor')),
 (202,'price_calibration',('late240','results'),('coherent_raw','coherent_anchor')),
 (203,'own_print_flow',('late240','results'),('current_reduced','checkpoint_revision')),
 (205,'price_calibration',('continuous','results'),('coherent_raw','coherent_offset')),
)
EXCLUDED={104:'direct-only comparator',179:'prior-only gate diagnostic',180:'retrospective fee attribution',
          187:'impossible hindsight diagnostic',204:'forecast-only scoring'}

def path_for(p,fee):
    if p[0]=='broad480':return (p[0],p[1],fee,*p[2:])
    return (p[0],fee,*p[1:])

def nested(d,p):
    for k in p:d=d[k]
    return d

def metric(summary):
    r=summary.get('replay',summary);c=summary.get('concentration',r)
    n=float(r['pnl']);days=r['daily_net'];daily=[float(x) for x in days.values()]
    if not daily or not all(math.isfinite(x) for x in [n,*daily]) or abs(sum(daily)-n)>1e-4:
        raise ValueError('Historical daily net mismatch')
    if not 0<=r['wins']<=r['supported']<=r['intents'] or r['markets']<1:
        raise ValueError('Invalid replay counts')
    largest=float(c['net_without_biggest_win'])
    if not math.isfinite(largest) or largest>n+1e-4:raise ValueError('Invalid largest-win removal')
    return dict(markets=r['markets'],supported=r['supported'],wins=r['wins'],net=n,calendar_days=len(days),
                positive_days=sum(x>0 for x in daily),net_without_best_day=round(n-max(0.,max(daily)),8),
                net_without_biggest_win=largest,dates=sorted(map(int,days)))

def pair_status(a,b):
    both=lambda k:all(x[k]>1e-8 and x['supported']>0 for x in (a,b))
    pos=both('net');win=pos and both('net_without_biggest_win');day=pos and both('net_without_best_day')
    return dict(both_positive=pos,both_positive_sans_largest_win=win,both_positive_sans_best_day=day,both_positive_sans_either=win and day)

def rollup(rows):
    out=dict(appearances=len(rows),direct_positive=sum(r['centicent']['net']>1e-8 for r in rows),
             conservative_positive=sum(r['cent']['net']>1e-8 for r in rows))
    for k in ('both_positive','both_positive_sans_largest_win','both_positive_sans_best_day','both_positive_sans_either'):
        out[k]=sum(r[k] for r in rows)
    out['both_positive_with_20_supports_each']=sum(r['both_positive'] and min(r['cent']['supported'],r['centicent']['supported'])>=20 for r in rows)
    out['both_abstain']=sum(not r['cent']['supported'] and not r['centicent']['supported'] for r in rows)
    return out

def run(root):
    data={}
    for file,digest in REPORTS.items():
        b=(root/file).read_bytes()
        if hashlib.sha256(b).hexdigest()!=digest:raise ValueError('Report digest mismatch: '+file)
        data[int(file.split('_')[0][1:])]=json.loads(b)
    if set(data)!={n for n,_,_,_ in SPECS}|set(EXCLUDED):raise ValueError('Audit corpus incomplete')
    rows=[];families=defaultdict(list)
    for n,family,path,names in SPECS:
        for name in names:
            row=dict(milestone=n,family=family,cohort='/'.join(path),variant=name)
            for fee in FEES:row[fee]=metric(nested(data[n],(*path_for(path,fee),*name.split('/'))))
            if row['cent']['dates']!=row['centicent']['dates'] or row['cent']['markets']!=row['centicent']['markets']:
                raise ValueError('Fee route cohort mismatch')
            row.update(pair_status(row['cent'],row['centicent']))
            rows.append(row);families[family].append(row)
    union=set();date_sets=set()
    for r in rows:
        dates=tuple(r['cent']['dates']);date_sets.add(dates);union.update(dates)
    return dict(scope='Historical replay candidate appearances (not independent trials); no live fills, no selection gate, no promotion.',
                reports=len(data),excluded=EXCLUDED,source_digests=REPORTS,summary=rollup(rows),
                families={k:rollup(v) for k,v in sorted(families.items())},unique_calendar_date_sets=len(date_sets),
                union_calendar_days=len(union),both_positive=[r for r in rows if r['both_positive']],rows=rows,
                authorizes_orders=False,authorizes_promotion=False)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report-root',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if out.exists() or out.is_relative_to(Path(__file__).resolve().parent):raise ValueError('New private output required')
    r=run(a.report_root)
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
