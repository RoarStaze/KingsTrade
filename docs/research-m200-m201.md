# M200–M201: conditional settlement prior from the predecision side price

A fresh combined VWAP is a useful forecast prior, but is not the same
thing as a side-specific price underlying the print-support acquisition
proxy. Test that distinction with historical data. The fixed original
M90 support model, $0.10 debit ceiling, both modeled fee routes, entry
margin, receipt lock and hold-to-settlement replay remain unchanged.
No actual/live order, fill guarantee, model promotion, independent
holdout, protected/future label, or new source collection.

## M200: side last-price prior

The historical acquisition price proxy is own same-side last precheckpoint
print plus a preexisting $0.01 reserve. Subtract that reserve for a
last-price probability prior (clamped .001/.999 as the original VWAP
logit). It is **not** a contemporaneous executable ask. Compare raw prior,
and same seven-feature L2=30 conditional residual changing only the
market logit to the last-price logit. The raw last-price prior is below
modeled fee-inclusive cost by construction. Exact original M137/M190
broad 480 and M189/M197 late 240 controls reproduced before comparison.

### Broad 480s (18,430 matched historical markets)

| Fee | Model | Supported / wins | Modeled net | Joint dollar MSE |
|---|---|---:|---:|---:|
| direct centicent | factorized | 77 / 41 | -$0.5701 | .01799244 |
| direct centicent | VWAP offset | 42 / 13 | -$1.8237 | .01792570 |
| direct centicent | last raw | 0 / 0 | $0 | .01794093 |
| direct centicent | last offset | 5 / 4 | +$0.1313 | .01790895 |
| cent | factorized | 7 / 1 | -$0.5352 | .02403991 |
| cent | VWAP offset | 9 / 2 | -$0.5938 | .02391338 |
| cent | last raw | 0 / 0 | $0 | .02392990 |
| cent | last offset | 0 / 0 | $0 | .02389288 |

The direct last-offset model avoids many false value signals and has four
winning print-supported historical intents out of five, +$0.1313 modeled
after fees. Net minus largest win +$0.0685, minus best day +$0.0238.
Direct paired joint dollar error difference relative to VWAP offset is
-0.00001675 (descriptive 196-day interval [-0.00003330,-0.00000080]);
cent interval spans zero. However, this is extremely sparse on reused data, and the cent scenario
has no qualifying entries. Abstaining is not earning.

### Late 240s (1,226 overlapping July historical markets)

| Fee | Model | Supported / wins | Modeled net | Joint dollar MSE |
|---|---|---:|---:|---:|
| direct centicent | factorized | 48 / 29 | +$1.2097 | .04483429 |
| direct centicent | VWAP offset | 9 / 4 | -$0.1352 | .04287899 |
| direct centicent | last raw | 0 / 0 | $0 | .04288895 |
| direct centicent | last offset | 4 / 2 | -$0.0669 | .04284602 |
| cent | factorized | 3 / 1 | -$0.1232 | .06330591 |
| cent | VWAP offset | 2 / 1 | +$0.13102 | .06138837 |
| cent | last raw | 0 / 0 | $0 | .06136463 |
| cent | last offset | 0 / 0 | $0 | .06134647 |

The same-side last-price offset improves modeled dollar error compared
with the VWAP offset, but fails late direct economics. No robust profit
evidence at either horizon.

Private M200 report SHA-256
`44198eaeab0965b4fee5233aac4843a15c8756775b4dae134823fb7cc565d064`.

```bash
python king_last_price_anchor.py --archive-root /private/archive \
 --m137-report /private/m137_verified.json --m190-report /private/m190_verified.json \
 --m189-report /private/m189_verified.json --m197-report /private/m197_verified.json \
 --output /private/m200_new.json
```

## M201: isolate fresh/last price displacement

Test two fixed L2=30 market-offset models on the same cohorts:
(1) last-price logit with learned intercept only, and (2) last-price logit
plus a standardized single feature, fresh VWAP side logit minus the
same-side last-price logit. No other residual features or tuning. Exact
M200 factorized/VWAP/raw-last/last-offset replay comparators reproduce before
comparison on both horizons.

| Horizon / fee | Model | Supported / wins | Modeled net | Joint dollar MSE |
|---|---|---:|---:|---:|
| 480 direct centicent | last intercept | 0 / 0 | $0 | .01790074 |
| 480 direct centicent | disagreement | 0 / 0 | $0 | .01789926 |
| 480 cent | last intercept | 0 / 0 | $0 | .02387542 |
| 480 cent | disagreement | 0 / 0 | $0 | .02387333 |
| 240 direct centicent | last intercept | 0 / 0 | $0 | .04286315 |
| 240 direct centicent | disagreement | 1 / 0 | -$0.0999 | .04288482 |
| 240 cent | last intercept | 0 / 0 | $0 | .06132981 |
| 240 cent | disagreement | 0 / 0 | $0 | .06135656 |

The broad displacement model slightly improves mean dollar forecasting
error, but creates no qualifying historical opportunity. At 240s the
disagreement adds no useful economic signal and the one direct supported
intent loses. Abstention is not profit. This does not establish a
repeatable economic edge or motivate deployment.

Private M201 report SHA-256
`abd77ea1659ad5c8a42483f2062eb1a359f2ff86b51bd672297ac085b240bf50`.

```bash
python king_last_disagreement.py --archive-root /private/archive \
 --m137-report /private/m137_verified.json --m190-report /private/m190_verified.json \
 --m189-report /private/m189_verified.json --m197-report /private/m197_verified.json \
 --m200-report /private/m200_verified.json --output /private/m201_new.json
```
