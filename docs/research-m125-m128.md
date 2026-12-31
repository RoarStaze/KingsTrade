# M125–M128: independent source transfer and economic objective audit

Research-only experiments. The economic objective is to test whether a credible
settlement-value estimate identifies an opportunity after modeled acquisition
cost, rather than to optimize directional accuracy. Both sides remain eligible,
and the settlement-holding paper ledger and no-trade benchmark are unchanged.
Nothing here authorizes orders, live promotion, or claims of actual fills.

## M125 and M126: preregistered August tests (completed)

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
drawdown, largest-win removal, and day sensitivity. Source collection and both August tests are complete.
The explicit-source grid validated all 550 projected source-hour reads (22 days,
including overlapping warmup hours), 6,278,749 taker rows and 2,065/2,112
fixed 480-second features. There were 2,035/2,082 usable explicit-source market
observations, 1,890 inferred-source observations, and 1,844 intersecting
markets across 21 dates. Daily evaluation used 1,190 across 14 qualified days;
frozen transfer fit on 1,573 earlier July markets across 18 dates.

Modeled settlement net after fees (support/wins/net):

| Test / fee | Common | Inferred Lighter | Explicit Hyperliquid |
|---|---:|---:|---:|
| M125 daily / cent | 0/0 / $0 | 1/1 / +$0.08000 | 5/1 / -$0.35198 |
| M125 daily / centicent | 2/0 / -$0.19330 | 23/17 / +$0.16510 | 43/29 / +$0.21320 |
| M126 frozen / cent | 0/0 / $0 | 2/0 / -$0.19770 | 1/0 / -$0.09840 |
| M126 frozen / centicent | 61/35 / +$0.14440 | 112/70 / +$0.53740 | 78/43 / -$0.38640 |

The explicit daily direct result is small (+$0.0420 without its biggest
win, -$0.1490 on worst leave-one-day-out), negative at the conservative fee
route, and fails frozen horizon transfer. Neither source proves a reliable
economic edge, and there is no live promotion.

Source manifest SHA256
`6cbc40d327bc6aff763b12ba3b50ef89e7e2b8b481b1d03f7c94f6d4e0fb0606`;
private result SHA256
`7e2d89e4fa8f8fc51331f4e6918377d8013fdf5cc20702216349916945f536ec`.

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

## M128: opening-relative explicit price reference (July and August completed)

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
promotion basis. The preregistered August 480-second comparison used the same unmodified method.
Complete reference evidence was present on 1,804/1,844 matched markets;
1,163 were evaluated over 14 qualified days.

| Fee case | Common (support/wins/net) | Explicit flow | + opening reference |
|---|---:|---:|---:|
| cent | 0/0 / $0 | 4/1 / -$0.25198 | 5/3 / +$0.00622 |
| centicent | 2/0 / -$0.19330 | 39/24 / -$0.11410 | 71/48 / -$0.13960 |

The opening challenger does not establish a reliable economic advantage:
its six-tenths-of-a-cent conservative result becomes -$0.07558 without
its largest win; the direct fee case loses money. Reject the candidate.
The private per-day compact opening reference was independently checked
against the full canonical extraction for all 22 source days.

August reference SHA256
`84edc8bb1271a198de510d219bdd1d9be431e06082db926055e770d3271a4380`;
August report SHA256
`398387dd6cc736e64c084b029c1fef3f9968f23c6d44892eb9868583894f8217`.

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
