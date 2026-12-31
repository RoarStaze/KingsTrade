# M203–M204 — information added between paired BTC snapshots

Research only, on the already examined July BTC horizons archive. The
matched cohort comprises 1,226 later markets across 13 UTC days; 1,888
paired markets are indexed including earlier training. Each daily fit
uses only earlier markets with the preexisting 30-minute settlement
receipt embargo. This is an exploratory comparison, not independent
validation, actual executable prices, fills, or live orders.

## M203 — acquisition-conditioned settlement forecast

At the 240s decision, use both recorded predecision snapshots from the
same market. Compare a reduced current-only residual (coherent last-price
prior, fresh-minus-prior logit, standardized strike gap, cost, age) to
the same model with three added changes from 480s: coherent price logit,
fresh combined price logit, and standardized gap. If the earlier side is
missing, use the opposite side's signed snapshot. The index excludes
earlier support and settlement outcomes. The support model, fixed
$0.10 debit cap, regularization L2=30, all eligibility and fee assumptions
remain unchanged. Exact M200/M202 replay controls are checked.

| Fee | Model | Supported / wins | Modeled net | Conditional Brier | Joint dollar MSE |
|---|---|---:|---:|---:|---:|
| Direct | Factorized | 48 / 29 | +$1.2097 | .102107 | .0448343 |
| Direct | M202 coherent | 5 / 3 | +$0.0163 | .101453 | .0428403 |
| Direct | Current reduced | 1 / 0 | -$0.0999 | .101508 | .0428690 |
| Direct | Revision | 2 / 0 | -$0.1993 | .101712 | .0428857 |
| Cent | Factorized | 3 / 1 | -$0.1232 | .102579 | .0633059 |
| Cent | M202 coherent | 0 / 0 | $0 | .102216 | .0613380 |
| Cent | Current reduced | 0 / 0 | $0 | .102272 | .0613639 |
| Cent | Revision | 1 / 0 | -$0.0991 | .102485 | .0613857 |

Revision worsens both conditional Brier and net on both modeled routes.
None of these reused outcomes establishes a robust edge. Reject revision.

## M204 — unconditional settlement forecast

Fit once per market, not per supported option; exclude support from
both the training and evaluation selection. Same earlier-only dates.
Compare raw fresh and coherent priors, and fixed L2=30 current and
revision residuals, without entry selection.

| Model | Accuracy | Brier | Log loss |
|---|---:|---:|---:|
| Fresh raw | 85.400% | .1027763 | .327559 |
| Coherent raw | 85.400% | .1015258 | .324433 |
| Current offset | 85.889% | .1013764 | .324065 |
| Revision offset | 85.726% | .1015568 | .324608 |

Current offset gains six equivalent correct classifications over fresh
raw (ties count one half), paired descriptive accuracy interval
[-.241,+1.161] percentage points; Brier interval spans zero. Coherent raw
has a lower descriptive Brier interval [-.002408,-.000059] versus fresh
but identical accuracy. Revision loses two equivalent correct calls
against the current offset and worsens Brier. This forecast-only
diagnostic does not demonstrate an acquisition-conditioned profit.

No promotion or live changes. Report SHA256:
- M203 `9319330d456da7fbb798405d116a71fae7dbada687454031d3a510c4f27afcdc`
- M204 `2c04f39da07549a702891e711d2f33c67d6706b39b28454d831a6d4fd869b737`
