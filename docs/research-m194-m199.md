# M194–M199: calendar-regime specialists and robust settlement probability

Objective: improve conditional settlement value, not just historical win rate.
All tests use already-examined normalized historical archives, earliest-only
training and 30-minute settlement receipt embargo, unchanged M90 $0.10
maximum debit, fee scenarios, support proxy, one-position/hold-to-settlement
and entry rules. No actual orders, fills, independent holdout or model
promotion. No new source collection or protected/future labels.

## M194: completed earlier-month experts

Each qualifying completed earlier month independently fits the original
8-feature conditional win head (minimum 500 supported sides, seven supported
dates and twenty each win/loss). Three qualified months required. The
full earlier pooled support head is unchanged. Compare original factorized,
pooled matched months, mean, median and lower quartile of individual
conditional predictions without selection. 12,746 matched May–November
evaluation markets across 135 historical dates (March/April excluded by the
predeclared minimum). Exact M137 factorized comparator per included block.

| Fee route | Model | Supported / wins | Modeled net | Joint dollar MSE |
|---|---|---:|---:|---:|
| direct centicent | full / pooled months | 63 / 33 | -$0.5030 | .018656 / .018657 |
| direct centicent | mean | 455 / 239 | -$3.3583 | .018775 |
| direct centicent | median | 519 / 295 | -$3.0605 | .018761 |
| direct centicent | lower quartile | 139 / 77 | -$1.1434 | .018732 |
| cent | full / pooled months | 3 / 0 | -$0.2940 | .024967 / .024970 |
| cent | mean | 79 / 27 | -$1.61102 | .025132 |
| cent | median | 90 / 34 | -$1.86350 | .025101 |
| cent | lower quartile | 11 / 2 | -$0.78810 | .025024 |

Ensemble predictions worsened modeled net and dollar forecast error.

## M195: shared month-robust market offset

Same completed groups, but fit a shared market-logit offset + seven
standardized earlier features. Fixed L2=30 residual; compare equal-month mean
excess log loss with a smooth worst-month excess loss (log-mean-exp of 20
times the group excess loss, divided by 20). The benchmark is raw market
logit prediction within each earlier group, so irreducibly noisy months do
not automatically dominate. No objective/parameter sweep. Original support
head fixed; exact M137 and M190 comparisons on included blocks.

| Fee | Model | Supported / wins | Modeled net | Joint dollar MSE |
|---|---|---:|---:|---:|
| direct centicent | pooled VWAP offset | 29 / 8 | -$1.4737 | .01862644 |
| direct centicent | equal month | 30 / 9 | -$1.3222 | .01862817 |
| direct centicent | smooth worst month | 30 / 9 | -$1.3222 | .01862844 |
| cent | pooled VWAP offset | 5 / 1 | -$0.3396 | .02488630 |
| cent | equal month | 6 / 2 | -$0.2560 | .02489002 |
| cent | smooth worst month | 6 / 2 | -$0.2560 | .02489045 |

Equal/worst-group economics were identical; robust objective marginally
worsened average dollar error. No evidence of profitable generalization.

## M196: same experts by earlier UTC day at 240 seconds

Same M189 previously examined July 8–20 cohort (1,226 matched). Earlier daily
experts require at least 50 supported sides and ten observations of each
class, at least five qualified days; all target dates qualified. The pooled
same-day universe and M189 factorized results reproduce exactly. Individual
expert regressions are much smaller than month-level ones.

| Fee | Model | Supported / wins | Modeled net | Joint dollar MSE |
|---|---|---:|---:|---:|
| direct centicent | pooled baseline | 48 / 29 | +$1.2097 | .044834 |
| direct centicent | mean | 771 / 65 | -$24.5957 | .085785 |
| direct centicent | median | 772 / 66 | -$24.3656 | .086618 |
| direct centicent | lower quartile | 692 / 54 | -$20.8305 | .076551 |
| cent | pooled baseline | 3 / 1 | -$0.1232 | .063306 |
| cent | mean | 354 / 11 | -$14.80169 | .085869 |
| cent | median | 371 / 12 | -$15.25163 | .086821 |
| cent | lower quartile | 177 / 5 | -$6.73575 | .078230 |

Small day experts produce many historical false value signals: mean direct
65 wins among 771 supported intents and much worse dollar error. They are
rejected. The baseline's positive direct result is prior reused evidence,
not independently validated profit.

## M197: shared day-robust market offset

Apply M195's fixed equal/worst group loss at 240s while keeping earlier day
qualification, original pooled support head, exact M189 factorized replay.

| Fee | Model | Supported / wins | Modeled net | Joint dollar MSE |
|---|---|---:|---:|---:|
| direct centicent | pooled offset | 9 / 4 | -$0.1352 | .0428790 |
| direct centicent | equal day | 9 / 4 | -$0.1352 | .0428776 |
| direct centicent | smooth worst day | 7 / 3 | -$0.0665 | .0428744 |
| cent | pooled offset | 2 / 1 | +$0.13102 | .0613884 |
| cent | equal day | 2 / 1 | +$0.13102 | .0613853 |
| cent | smooth worst day | 2 / 1 | +$0.13102 | .0613795 |

The worst-day offset improves overall dollar forecast error relative to
factorized, but loses direct net and has only one cent modeled win; removing
that win leaves -$0.09988. No robust economic improvement.

## M198: partial pooling daily experts

Logit interpolate each prior-day expert toward the same-group pooled
conditional prediction using fixed n/(n+500), with n earlier supported rows.
500 is M194's fixed minimum month side sample. Reproduce all day-model
reference replays (original and unshrunk M196 variants) exactly before
comparing. No parameter tuning.

| Fee | Model | Supported / wins | Modeled net | Joint dollar MSE |
|---|---|---:|---:|---:|
| direct centicent | shrunk mean | 86 / 24 | -$3.2055 | .047502 |
| direct centicent | shrunk median | 84 / 23 | -$3.1416 | .047495 |
| direct centicent | shrunk lower quartile | 58 / 18 | -$1.4423 | .047175 |
| cent | shrunk mean | 2 / 1 | +$0.65165 | .064751 |
| cent | shrunk median | 2 / 1 | +$0.65165 | .064757 |
| cent | shrunk lower quartile | 1 / 0 | -$0.0991 | .064482 |

Shrinkage reduces the earlier expert's excessive modeled losses, but still
underperforms the same pooled reference in direct net and both fees' dollar
error. The two cent small positive columns are the same two intents, and
without the largest win lose $0.0991. Not profit evidence.

## M199: anchor each day to market price

Use the original fixed unit market prior + seven-feature L2=30 residual
separately per earlier day. Aggregate mean, median, lower quartile. Same
M196 date groups, pooled original support, exact M189 factorized and M197
pooled-offset comparator.

| Fee | Model | Supported / wins | Modeled net | Joint dollar MSE |
|---|---|---:|---:|---:|
| direct centicent | mean | 4 / 1 | -$0.1798 | .0429263 |
| direct centicent | median | 4 / 2 | +$0.0162 | .0429233 |
| direct centicent | lower quartile | 2 / 1 | +$0.0149 | .0428930 |
| cent | mean | 2 / 1 | +$0.00212 | .0614420 |
| cent | median | 2 / 1 | +$0.00212 | .0614203 |
| cent | lower quartile | 1 / 0 | -$0.09988 | .0613926 |

Anchoring the individual short-sample experts greatly reduces the excess
false positives seen in M196, at the cost of very sparse entries. No tested
variant earns reliably after removing its largest win. The original
factorized direct baseline +$1.2097 remains stronger in this reused sample.
None is promoted.

## Reproduce on private historical inputs

The reports and original normalized archives are private research inputs,
not committed to GitHub.

```bash
python king_month_experts.py --archive-root /private/archive --prior-report /private/m137_verified.json --output /private/m194_new.json
python king_robust_month_anchor.py --archive-root /private/archive --prior-report /private/m137_verified.json --m190-report /private/m190_verified.json --output /private/m195_new.json
python king_day_experts.py --archive-root /private/archive --prior-report /private/m189_verified.json --output /private/m196_new.json
python king_robust_day_anchor.py --archive-root /private/archive --prior-report /private/m189_verified.json --output /private/m197_new.json
python king_shrunk_day_experts.py --archive-root /private/archive --m189-report /private/m189_verified.json --m196-report /private/m196_new.json --output /private/m198_new.json
python king_anchored_day_experts.py --archive-root /private/archive --m189-report /private/m189_verified.json --m197-report /private/m197_new.json --output /private/m199_new.json
```

Use one BLAS thread for exact report reproducibility. Private report SHA-256:
* M194 `93b8744e20aef841714dd7a69c67d57f9ee67838c36b230046febe721d48cf8f`
* M195 `3580f269bc1156809c464c7dc251dfd4381078877e1750de0a3505243bd44adc`
* M196 `c70fa7e1ccce54b2f5367998627bba4db8512bc8bc2bf102a38463ab8143f83c`
* M197 `e72dc27bf87c41e071f137b8a011450579d5c01e4db26160ce8820b97c8699ae`
* M198 `77d9544d0eea47b000eb3ba0ca69ce49ab88f6b0700e23188d4021bba301ab42`
* M199 `1c9c4604e3c2dd647218741eb21abba95940d1c95a15922cb957350afd9a63f8`
