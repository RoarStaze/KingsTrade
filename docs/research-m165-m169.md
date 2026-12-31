# M165–M169: quote motion, acquisition support, and stored-history forecast tests

Offline research on previously examined historical settlement labels. No
independent prospective validation, live orders, realized fills or profit.
All modeled returns use the original fixed hold-to-settlement policy and
alternative fee scenarios, where acquisition evidence is available.

## M165: actual earlier/later quote trajectory ablation

Isolate the earlier 480s to later 240s market-logit change as the sole
fixed prior feature. M161 comparator reproduced on all 1,226 markets.
Raw 85.400%, common anchor 85.563%, quote-only path 85.726% (4 additional
correct vs raw, paired day-cluster interval −.081 to +.739pp). All four
additional correct predictions from 60 near-coinflip markets: 53.33%
versus 60%, interval −2.0 to +12.5pp. Too small for proof.
Direct raw 9/3 −$0.3349, common 10/7 +$0.3526, path 10/3 −$0.45.
Conservative path 3/1 −$0.09528 equals raw, common +$0.13102.
No economic improvement. Report SHA256
`2828bf1f6f456a874fc5a1723e43221baabed5d79fd0a25e077784eaa4bc89a2`.

## M166: larger 480s fresh-minus-stale quote proxy

Different from M165 actual paired checkpoints: single normalized price
change vs earlier stale price, not used as entry price or support.
Direct overall 18,430 markets raw 76.432%, motion 76.473% (+.041pp,
interval −.081 to +.154pp); Brier .160275 to .160261.
Near coinflip 1,659 markets raw 54.159%, motion 54.611%, paired interval
−.896 to +1.743pp and worsens Brier. Direct motion 56/21 −$1.30 vs raw
45/17 −$1.07 and base 77/41 −$0.5701. Conservative motion 12/1 −$1.0032
vs raw 11/1 −$0.8755. No robust forecast or economic improvement.
Report SHA256 `bfa2788a97ee8d8e14585aaa84d93f77d3f82819e799540d5b4f3c7494a1bf36`.

## M167: prior out-of-fold support-head intercepts

Each monthly fit uses earlier resolved labels only; collect previous
out-of-fold original support-head estimates and route-specific support
labels and fit L2=30 separate additive logit intercepts for win/loss
groups, minimum 1,000 observations, 7 receipt days, 20 of each support
state per group, strictly earlier receipt cutoff. No outcome-dependent
head selection at prediction time. Exact full raw baseline reproduced.

Direct matched raw 44/17 −$0.9738 vs calibrated 45/18 −$0.7811.
Conservative both 10/1 −$0.7773. Direct loss-group support Brier .058731
to .058518, win-group .069351 to .069048; small mixed calibration
changes, not profitable. Directional prior unchanged. No promotion.
Report SHA256 `aaedeab24e7884cbc2d3a56b0163b7649a4178fe8606318386e10e97150981bd`.

## M168: isolated 60-second source taker imbalance

Fixed source-aware unit market-prior logistic offset with one signed
60s taker-volume imbalance, explicit venue, inferred venue or their
arithmetic mean. Same earlier-only outcome-conditional support heads,
exact original base replays, both fee proxies, July daily 240, August
daily 480, frozen July to August. No source collection.

| Direct modeled | Raw reverse | Inferred venue | Explicit venue | Mean flow |
|---|---:|---:|---:|---:|
| July daily | -$0.1401 | -$0.2699 | -$0.1779 | -$0.0786 |
| August daily | -$0.0565 | -$0.0846 | -$0.0147 | -$0.0848 |
| Frozen transfer | -$0.0646 | -$0.0065 | -$0.3583 | -$0.1602 |

Frozen raw accuracy 77.169%, mean flow 77.603% but Brier worse
(.159888 vs .160036). Tiny conservative daily source positives fail
frozen replay (mean/inferred −$0.10) and direct fee evidence. No
candidate shows repeatable profitability. Report SHA256
`c2161370a5f4d91701818f04d0b88fddec57c085c009120716ca96340907783a`.

## M169: stored additional October–November BTC forecast archive

Previously created private BTC480 normalized futures/USD archive, source
SHA256 `b96f70ee2247543ba9d5e140f0ff70c69c338c36d8b1a544ea6e19b503e710e0`,
5,120 rows October 1–28 and November 2–27. Not part of prior KingsTrade
M158 broad archive; previously examined by KalshiEdge, so not independent.
No specific executable print-support evidence. Evaluate only forecasts,
not P&L or hypothetical fills. Exact normalized schema validates USD fast
gap, USDT gap, timestamps, quote features and protected ceiling.

Fixed weekly expanding previous-label fit, 30-minute receipt embargo,
prior-only location correction on each decision day, original minimum
coverage. 4,839 corrected-feature matches, 3,320 scored target rounds.
First October 13 block fails matched earlier training minimum and is
excluded before model fitting, not selected by model outcome.

| Model | Accuracy | Brier |
|---|---:|---:|
| Raw market | 74.217% | .168922 |
| USDT normal proxy | 61.295% | .300026 |
| USD fast normal proxy | 74.187% | .172902 |
| USDT unit anchor | 74.458% | .168558 |
| USD unit anchor | 74.578% | .168568 |
| USD prior-corrected anchor | 74.578% | .168570 |
| Quote-motion unit anchor | 74.578% | .168600 |

USD reference materially improves the standalone structural direction
score compared with USDT; raw market remains better calibrated. USD
anchor accuracy gain +.361pp (day-cluster interval −.030 to +.771pp),
not a reliable edge; Brier gain interval crosses zero. Near coinflip
329 markets raw50.152%, USD anchor53.799% (paired interval −.300 to
+7.943pp). No promotion. Use official settlement source only when
lawfully available; existing USD reference is a proxy, not settlement
ground truth.
Report SHA256 `55a43d7c0c9b7a476fe36f40b9d35ecc04b1d1889915928aac8e3cf8d6bd408d`.
