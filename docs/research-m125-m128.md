# M125–M128: independent source transfer and economic objective audit

Research-only experiments. The economic objective is to test whether a credible
settlement-value estimate identifies an opportunity after modeled acquisition
cost, rather than to optimize directional accuracy. Both sides remain eligible,
and the settlement-holding paper ledger and no-trade benchmark are unchanged.
Nothing here authorizes orders, live promotion, or claims of actual fills.

## M125 and M126: preregistered August tests (collection underway)

Use the same explicit-symbol crossed BTC taker projection from the public AWS
Hyperliquid analytics archive used by M119. Only the previously approved eight
source columns are used, with immutable per-hour hashes and ETag evidence.
The block clock is a proxy for availability, not a measured client receipt.
The independent August 1–22 480-second source grid (July 31 hour 23 warmup) is
matched to the already available M111 normalized archive and immutable inferred
Lighter feature grid. No new contract records are acquired.

- M125: fixed M111 daily expanding train on earlier available settlements only.
  Compare common 8-input, Lighter 14-input and explicit BTC 14-input models.
  The receipt embargo is 30 minutes; minimum earlier fit 500 markets across
  seven days, and aggregate evaluation minimum 500 across seven days.
- M126: fit all three models on the exact earlier M119 matched July 240-second
  population before August 1, freeze, and compare the same August 480-second
  targets. This is a separate horizon-transfer hypothesis, not a retuned model.

Retain fixed model regularization, both modeled fee cases, the all-inclusive
$0.10 debit scenario, existing economic thresholds, support proxy, risk rule,
and settlement hold. Report matched economic error, supported wins, net,
drawdown, largest-win removal, and day sensitivity. August results are pending;
the source grid has been tested for strict clock and source identity, not
qualified as a profitable strategy.

Preregistration hashes: M125
`5a5d8a0cb69c28108af09244777d561a99b56b5fd51f140e937bb01561870402`,
M126 `b8af16bf2f21221691ee12f6d737174d016274b0be6ced73b57483bad2e2336f`.
Run using private authorized files:

```sh
python king_aug_explicit_compare.py --archive-root "$ARCHIVE" \
  --source-grid-manifest "$AUGUST_MANIFEST" --source-grid-manifest-sha256 "$AUGUST_SHA" \
  --august-lighter-features "$AUGUST_LIGHTER" \
  --july-source-grid-manifest "$JULY_MANIFEST" --july-lighter-features "$JULY_LIGHTER" \
  --output "$PRIVATE_REPORT"
```

## M127: dollar-versus-unit objective attribution (completed)

The existing all-in debit cap creates unequal proposed quantities. Test whether
ranking the same eligible sides by modeled total-dollar expected net instead of
per-unit expected net could explain weak economics. No candidate is added:
every side must pass the existing identical unit/conditional thresholds and
risk rule. Reconstruct earlier-only M119 July and M111 August daily predictions,
and verify each original ledger exactly before comparing the two rankings.

Results: all ten model/fee/calendar combinations reproduced exactly. Across
both calendars, both fee routes, and five model/calendar combinations, the
number of dual-eligible markets and rank disagreements was **zero**. All 194
historical intents across overlapping comparisons were identical, and all
modeled economic results were unchanged. Ranking was not a bottleneck in this
historical cohort. Do not interpret overlapping model counts as independent
trades. No actual fills, no new holdout, and no profit claim.

Private report SHA256
`2374f6f59313835063e769139aa2a387d4fb0944ea6bbc250960c34203970952`.
Spec SHA256 `0a28e805a5a923df71af9adae2898f57ad4d0ba843a3e6d89bb292f46f73ebd9`.

```sh
python king_dollar_ranking_audit.py --archive-root "$ARCHIVE" \
  --july-source-grid-manifest "$JULY_MANIFEST" --july-lighter-features "$JULY_LIGHTER" \
  --august-lighter-features "$AUGUST_LIGHTER" --july-report "$M119_REPORT" \
  --august-report "$M111_REPORT" --output "$PRIVATE_REPORT"
```

## M128: opening-relative explicit price reference (July completed, August pending)

Predeclare a single new signed feature: log ratio of the arithmetic mean BTC
taker prices from twelve five-second as-of samples ending at the decision
minus 17 seconds versus the mean of the twelve samples ending at the market
opening minus 17 seconds. Samples use only source-available events strictly
before each sample time, with both clocks at most 10 seconds old. Missing
samples exclude the whole market from all three comparisons. This is a
derivative BTC price proxy, not the official settlement index.

On the existing July 240-second cohort, 1547/1573 matched markets have
complete reference inputs. 908 were evaluated by the fixed earlier-only daily
procedure. The 15-input reference challenger underperformed both common and
14-input explicit-source controls, including higher joint payoff MSE. Modeled
net after fees:

| Fee case | Common (support/wins/net) | Explicit flow | + opening reference |
|---|---:|---:|---:|
| cent | 1/0 / -$0.09910 | 3/0 / -$0.29625 | 6/0 / -$0.59509 |
| centicent | 26/13 / +$0.76640 | 36/14 / -$0.63110 | 40/10 / -$1.62520 |

The centicent common result becomes -$0.02420 without its largest win; neither
new feature model shows reliable profitability. Reject the July evidence as a
promotion basis. The preregistered August 480-second matched comparison remains
pending; do not change the method based on the July result.

Spec SHA256 `1f109473c0de3ba0f9549976c3615c6eb8024b1e5d6b225a2ffbe8d11a943186`.
July feature SHA256 `9e2b94248f7be6b1392f0fe5df6b18a338bc69ab53ee1cfe063473f328076b90`;
July report SHA256 `eb22c6c0a15433ed76a10f67d855e7c7c90912fdf01abb6164276a7992bcbd3f`.

```sh
python king_opening_reference.py --source-grid-manifest "$MANIFEST" \
  --source-grid-manifest-sha256 "$MANIFEST_SHA" --checkpoint 240 --output "$OPENING_FEATURES"
python king_opening_value_compare.py --archive-root "$ARCHIVE" \
  --source-grid-manifest "$MANIFEST" --source-grid-manifest-sha256 "$MANIFEST_SHA" \
  --lighter-features "$LIGHTER_FEATURES" --opening-reference "$OPENING_FEATURES" \
  --opening-reference-sha256 "$OPENING_FEATURES_SHA" --checkpoint 240 --output "$PRIVATE_REPORT"
```

Use checkpoint 480 only for the pinned August grid. These are reused historical
outcomes and print support proxies, not independent prospective results or
execution proof. No user account, protected holdout, live orders, or promotion.
