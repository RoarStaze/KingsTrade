# M210 — conditional YES/NO calibration asymmetry

Economic objective: distinguish settlement calibration conditional on a
historical acquisition proxy from the market's directional forecast.
The hypothesis is motivated by Jonathan Becker's
[The Microstructure of Wealth Transfer in Prediction Markets](https://ssrn.com/abstract=7217640)
(2026 preprint, DOI 10.2139/ssrn.7217640). Its aggregate Kalshi analysis
finds asymmetry in returns by contract direction, attributed to affirmative
framing and order-book role. Those aggregate results do not establish
that BTC ABOVE/BELOW contracts have the same effect. No data, code or
text from that work was imported.

The existing M190 conditional model represents side-relative features,
with a common intercept but without an explicit YES/NO indicator.
Add exactly one predecision indicator (YES +1, NO -1), retaining
the same market-logit offset, seven standardized common features,
market-balanced supported-side labels and L2=30. Keep the original
support head fixed and all original M90 entry, debit, fee, holding
and risk assumptions unchanged. No feature selection or threshold sweep.

Use the nine M190 March–December blocks, each fitted on earlier
settlement receipts with a 30-minute embargo. Reproduce both M190
factorized and unweighted conditional anchors' exact replays block by
block and pooled. All 18,430 target rounds are previously examined
history; they are not a new holdout. A print proxy is not a fill.

| Modeled fee | Model | Supported/wins | Modeled net | Conditional Brier | Joint dollar MSE |
|---|---|---:|---:|---:|---:|
| direct centicent | factorized | 77/41 | -$0.5701 | .160105 | .01799244 |
| direct centicent | M190 anchor | 42/13 | -$1.8237 | .160001 | .01792570 |
| direct centicent | signed side | 45/17 | -$0.8538 | .160012 | .01792740 |
| cent | factorized | 7/1 | -$0.5352 | .160947 | .02403991 |
| cent | M190 anchor | 9/2 | -$0.5938 | .160923 | .02391338 |
| cent | signed side | 9/2 | -$0.5938 | .160932 | .02391648 |

Direct modeled loss improved relative to the weak M190 anchor, but
remained worse than the original factorized comparator and no-trade
($0). Conservative results were unchanged. Conditional Brier and
joint dollar MSE worsened against the anchor for both fee routes.

The estimated signed coefficient is positive for the first three
blocks and negative for the remaining six under both fee scenarios;
the effect is small (range roughly -0.0164 to +0.0239). This is not a
persistent direction-specific premium. Descriptive supported-side
calibration residuals are recorded separately but are not matched at
equal price and cannot establish a causal framing or maker/taker effect.
The direct joint-dollar paired change has a day-cluster interval
crossing zero; the conservative interval is positive (worse error).
No repeatable economic improvement, no promotion, no new orders.

Private report SHA-256:
`90259f71b9beec4b4824c1d0b9e1d11ae6680d6a8944f6f8cfb1ef0c73ad76e7`.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_side_asymmetry.py \
 --archive-root /private/normalized --prior-report /private/m190_verified.json \
 --output /private/m210_new.json
```
