# M178–M183: supported conditional price calibration and fixed evidence diagnostics

Offline reused historical label and print-support research. No new
external sources, protected outcomes, live orders, actual fills or
promotion.

## M178: fixed partially pooled support-conditional price bins

Five predetermined raw-price bands, global and per-band intercepts with
L2=30 and original market-balanced earlier supported-side labels; same
M137 acquisition heads, matched raw/logistic/isotonic/factorized exact
replays. Direct 25/11, net −$0.4735 versus factorized 77/41 −$0.5701,
raw 52/19 −$0.9555. Conditional Brier .160066 vs factorized .160105.
Conservative 6/0 −$0.5861 vs factorized −$0.5352; no robust profit.
Conditional supported-side probability is not an unconditional forecast.
SHA256 `1ff98cae2480a756a2b25724fa01d07b1b76e909731d0ac0d241600a1f377acd`.

## M179: strict earlier evidence for any positive fixed edge band

M174 raw and intercept exact baseline/band controls reproduced.
For each target block, require both modeled fee routes to pass minimum
earlier 30 supported proposals/14 decision days, at least two positive
prior blocks and no negative included block, positive total excluding
largest win and best day, and positive lower paired UTC-day uncertainty
bound, with all prior settlement receipts before block−30 minutes.
No positive band passes for either model in any of the nine blocks.
No qualified diagnostic proposals, no profit, no margin lowering.
SHA256 `dbbeff06af752fa0837b7a62bcab864cd6d51bda673e981d8642a0bdf93d0505`.

## M180: unchanged USD archive fee attribution

Exact M177 raw/intercept/raw USD anchor/market-probit residual replays
at both modeled fee routes. Direct raw quote near break-even:
+$0.0823 gross before fees, $0.0870 modeled fees, net −$0.0047, 26
supported intentions/13 wins; net without largest win −$0.1555.
USDT residual gross +$0.0432, cost $0.0792, net −$0.0360.
USD anchor gross −$0.2570 before $0.099 fees, net −$0.3560.
USD residual gross −$0.2399 before $0.1346 fees. Conservative all
gross negative. Realized support-proxy conditional win forecast error
exceeds support effects; not only a fee problem. No fee-free strategy.
SHA256 `3a3dd5c2bb9f8280165beab49d74b773726627af242d448c9b2e297453e731fb`.

## M181: stored ETH quote-only single-feature anchors

Previously created private ETH quote feature archive, exact SHA256
`c59bb38dadaa71ccde7e70706a131bd0227c7790b78029a1b72607336341ce93`,
8,667 causal prior-minute ETH quote vectors and exact matched underlying
BTC signed archive identities; 8,666 retained BTC print-option rows.
No new access to source endpoints. Fixed ETH prior quote logit vs
ETH prior quote minus BTC current p, single residual in unit BTC market
logit offset; shared earlier common8 support heads. Earlier-only May,
June, July chronological replay.

Direct raw11/4 −$0.2823, intercept19/9 +$0.0697 (−$0.1528 without largest),
ETH logit14/7 +$0.1317 (−$0.0908 without largest), ETH difference20/9
−$0.2420. Conservative raw3/1 +$0.0107 (−$0.1994 without largest),
intercept and both ETH anchors2/0 −$0.1981 each.
Direct raw direction76.921%, intercept76.812%, ETH logit76.799%,
ETH diff76.758%. No robust positive edge or directional gain.
SHA256 `1fb69abf532f9cb5085ea2ab2b0c92b7756f0232c4d84b1a56e6c449ed185f8c`.

## M182: fixed predecision own-contract taker imbalance

Exact signed February/March historical 15/30/60-second own market trade
flow vectors and 5,418 matched BTC rows. Earlier appearance/availability
windows per archived producer, no new source collection. Fixed 15s/60s
signed taker imbalance single-feature unit anchor, same original support
heads, both modeled fee scenarios.

Direct raw forecast74.653%, intercept74.677%, either flow74.725%;
raw2/0 −$0.1924, intercept1/0 −$0.0962, flow15 4/0 −$0.3876,
flow60 4/0 −$0.3861. Conservative raw/anchor/flow all 1/0 −$0.0982.
No economic gain. SHA256
`8ec27d4d401e2fac07abc1d90ccee870ab257baa7c402624b2d8bd371ec2ef9f`.

## M183: predecision own-contract price momentum

Same M182 exact raw/intercept controls and common support heads.
Fixed 15s and 60s YES print price movements and acceleration
(4*change15−change60)/3; individual one-feature anchor, unchanged fee
and acquisition-policy assumptions. Direct raw accuracy74.653%,
intercept74.677%, momentum15 74.964%, momentum60 74.558%, acceleration
74.916%. Acceleration-minus-intercept +.239pp, paired day-cluster
interval −.168 to +.623pp. Direct raw2/0 −$0.1924, intercept1/0
−$0.0962, momentum15 4/2 −$0.1069, momentum60 3/0 −$0.2914,
acceleration5/3 +$0.0864, without biggest win −$0.0644.
Conservative acceleration1/0 −$0.0967 and all other candidates negative.
Sparse simulated positive, not robust. SHA256
`97ae9554bfd8bfe76885cd3bc6afc1b26a2b15d80a3addcf578273712a850c3c`.
