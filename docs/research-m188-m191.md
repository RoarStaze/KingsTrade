# M188–M191 — Economic sensitivity of conditional settlement forecasts

The objective is fee-inclusive settlement value, not a direction quota. These
are research-only replay experiments on **previously examined** historical
BTC 15-minute normalized archives. Public print support is a proxy, not actual
fills. No live orders, trading rule changes, model promotion, protected/future
labels, or new source collection.

M188 reproduces the M137 calendar and original factorized conditional
settlement head exactly. It keeps the original acquisition-support model,
eight features, regularization, earlier-only training with a 30-minute
settlement-receipt embargo, original M90 all-inclusive $0.10 debit, fee
scenarios, entry margin, and hold-to-settlement logic. It changes only the
conditional label weights: market-balanced weights, then those weights
multiplied by modeled quantity or quantity squared, normalized to original
weight mass. Quantity is determined from predecision price/fee scenario.
The latter weighting relates to dollar squared payout error; it is not an
optimized policy.

## M188: historical broad 8-minute cohort

18,430 evaluation markets across 196 earlier historical days. Dollar MSE is
market-balanced, per available side, and measured on modeled joint net payout.

| Fee | Model | Joint dollar MSE | Supported / wins | Modeled net |
|---|---|---:|---:|---:|
| direct centicent | baseline | .01799244 | 77 / 41 | -$0.5701 |
| direct centicent | quantity | .01796891 | 280 / 145 | -$3.1119 |
| direct centicent | quantity squared | .01806813 | 2,321 / 1,299 | -$17.0452 |
| cent | baseline | .02403991 | 7 / 1 | -$0.5352 |
| cent | quantity | .02397899 | 171 / 63 | -$4.10808 |
| cent | quantity squared | .02413115 | 1,014 / 392 | -$20.83639 |

Quantity weighting offers a tiny average dollar-error reduction (paired
day-bootstrap intervals cross zero) but substantially worsens selected
opportunity economics. Squared weights are worse. Reject as a profit
improvement at this horizon.

## M189: four-minute daily earlier-only sensitivity

1,226 matched evaluation markets, July 8–20, previously used by M104, with
the exact original direct daily baseline reproduced. Same fixed weight
recipes; no selection based on M188. Cent route newly evaluated on same
cohort.

| Fee | Model | Joint dollar MSE | Supported / wins | Modeled net |
|---|---|---:|---:|---:|
| direct centicent | baseline | .04483429 | 48 / 29 | +$1.2097 |
| direct centicent | quantity | .04410420 | 10 / 5 | +$0.8783 |
| direct centicent | quantity squared | .04706455 | 0 / 0 | $0 |
| cent | baseline | .06330591 | 3 / 1 | -$0.1232 |
| cent | quantity | .06233951 | 4 / 2 | +$0.92495 |
| cent | quantity squared | .06366228 | 0 / 0 | $0 |

The single largest win contributes $0.7906 direct and $0.75075 cent to
quantity-weighted net; leave-best-day direct -$0.0564 and cent -$0.0991.
This is a sparse, concentrated result on reused history, not a profitable
candidate verdict. Abstention is not profit.

## M191: fixed earlier-only block sensitivity

Instead of daily refitting, freeze fits at July 8, 12, and 16 on earlier
receipt-eligible data using the original M77 calendar geometry; retain
M189 matched 1,226 markets and same weight design. One continuous ledger.

| Fee | Model | Joint dollar MSE | Supported / wins | Modeled net |
|---|---|---:|---:|---:|
| direct centicent | baseline | .04522815 | 51 / 28 | -$0.0378 |
| direct centicent | quantity | .04438405 | 8 / 5 | +$1.0712 |
| direct centicent | quantity squared | .04729365 | 0 / 0 | $0 |
| cent | baseline | .06355358 | 3 / 1 | -$0.1238 |
| cent | quantity | .06249568 | 1 / 0 | -$0.0991 |
| cent | quantity squared | .06380503 | 0 / 0 | $0 |

Direct quantity improves joint dollar MSE by .0008441, with descriptive
13-day paired interval [-.001283,-.000442]; cent error also improves, but the
net result is negative. Direct return without the largest win is +$0.2806;
without the best day it is -$0.0609. All these calendars overlap; no
independent profit proof and no model/threshold selection.

## Reproduce

Private inputs: the exact M137 signed normalized archives; M104 prior report,
and M137 report. No source or detailed private replay tape belongs in Git.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_economic_weight.py \
 --archive-root /private/archive --prior-report /private/m137_verified.json \
 --output /private/m188_new.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_late_economic_weight.py \
 --archive-root /private/archive --prior-report /private/m104_verified.json \
 --output /private/m189_new.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_frozen_economic_weight.py \
 --archive-root /private/archive --prior-report /private/m189_new.json \
 --output /private/m191_new.json
```

Reports: M188 SHA-256
`07187d90810d0535274e953ba49ea79e5057b3429422194168901c85fc1e49cc`;
M189 `ae5539925055944939a8a70c02a70277344482dac4ac520de224fab4a472f2a9`;
M191 `7a3fcbdcdf324e066997070295dc17807366a718f7a950f63049a2003c5049fb`.

## M190: market-offset conditional model

As a fixed alternative to the unconstrained logistic head, use the fresh
market logit with a unit direct coefficient, then a learned intercept and
standardized seven-feature residual regularized at L2=30. Other features
can still contain price information; this is not an assertion that the
effective total price response is mathematically constrained. Same earlier
M137 cohorts, support head, and mass-normalized weights as M188.

| Fee | Model | Joint dollar MSE | Supported / wins | Modeled net |
|---|---|---:|---:|---:|
| direct centicent | unweighted offset | .01792570 | 42 / 13 | -$1.8237 |
| direct centicent | quantity offset | .01793105 | 103 / 42 | -$2.3089 |
| direct centicent | squared offset | .01800556 | 1,324 / 701 | -$11.5904 |
| cent | unweighted offset | .02391338 | 9 / 2 | -$0.5938 |
| cent | quantity offset | .02393077 | 56 / 15 | -$2.1935 |
| cent | squared offset | .02403620 | 635 / 239 | -$12.92285 |

The unweighted offset's broad historical dollar-error improvement over
factorization is descriptive and does not improve the net selected
opportunities. Neither weighting nor adding a market offset solves the
economic bottleneck. No live promotion.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_economic_anchor.py \
 --archive-root /private/archive --prior-report /private/m137_verified.json \
 --output /private/m190_new.json
```

M190 report SHA-256
`eb7e0435e388345e4f2ffa81d7c175f7b041ef463884902e8c56909cb768c8c8`.
