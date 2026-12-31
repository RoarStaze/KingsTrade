# M213 — earlier January training expansion

Objective: test whether expanding earlier training history improves the King's
fee-inclusive settlement-value estimates without changing the decision rule.
All outcomes were previously examined. This is exploratory research, not an
untouched test or actual account return.

The exact M212 January source and M138 original archives were reused. The
same nine calendar blocks (March through December 2, 18,430 matched markets,
196 UTC dates) were held fixed. The M138 factorized and raw reverse models
were fitted using the original earlier-only expanding history, then with the
additional January 14–31 history. Every M138 control replay matched exactly.
No overlapping market closes were permitted, and the identical settlement
receipt embargo preceded each target block. The extra eligible training
history was 1,386 direct-centicent / 1,315 conservative-cent markets per
block. No change to side, pricing, fee, support, sizing or hold-to-settlement
rules. No new external data requests.

| Fee scenario / model | Original supports / wins, net | Expanded supports / wins, net |
|---|---:|---:|
| Centicent / factorized | 77 / 41, -$0.5701 | 28 / 13, -$0.7300 |
| Centicent / raw reverse | 45 / 17, -$1.0700 | 43 / 17, -$0.8715 |
| Cent / factorized | 7 / 1, -$0.5352 | 4 / 1, -$0.2374 |
| Cent / raw reverse | 11 / 1, -$0.8755 | 10 / 1, -$0.7755 |

Fixed hypothetical ten-cent all-inclusive debit; realized modeled net is
not an actual fill. All expanded variants lose after cost. The no-trade
comparator remains $0. Removing the worst or best day does not make any
expanded variant profitable.

Paired joint-dollar prediction MSE improves slightly with the factorized
model (direct -0.00003172, exploratory day-block interval
[-0.00004634, -0.00001568]; cent -0.00003689
[-0.00005491, -0.00001687]). Raw-reverse MSE instead increases
(+0.00000414 direct and +0.00000485 cent; respective intervals exclude zero).
These are retrospective comparative error intervals, not evidence of an
economic edge. Better average payoff calibration did not translate to
profitability; the factorized direct result deteriorated. Do not promote.

Reference report SHA-256
`c688e416866bef5376f76513b474351a3564adebbf3138b669b5b5a3664b65a3`.
Prespecified comparison SHA-256
`1086fa4699f0a04efe86095bc72ea9a171bfa594fb67030bcd198ed78973385c`.
Report SHA-256
`b7d1055ec104446b51a0ba3ccce87ea2e8899726f6517e68cd0f1412fd566ddf`.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_january_expansion.py \
 --archive-root /private/normalized \
 --jan /private/KalshiEdge_BTC480_Jan_Side_Price_Normalized_20260114_20260131.json \
 --feb /private/normalized/KalshiEdge_BTC480_Feb_Recipe_Normalized_20260201_20260228.json \
 --reference /private/m138_verified.json --output /private/m213_new.json
```
