# M132–M136: source coverage, ensemble and coherent joint-state research

All numbers are **offline historical print-support simulations**, not actual fills,
account P&L, or pristine out-of-sample confirmation. Previous prospective locks,
production settings, and live order permissions are unchanged.

## M132: combined depth/flow hypothesis not evaluated

The predeclared August 480-second depth/flow test had a fixed 529-hour
calendar. Anonymous public-source collection was interrupted by a network
access policy restriction after 170 validated BTC L2 hourly objects. We stopped
source access and did not substitute another endpoint or change the test dates.
Those objects contain 113,969 valid aggregate snapshots, no invalid snapshots;
676 label-free checkpoint features met the original 17-second cutoff and
30-second maximum age. The source intersection contained 655 markets over
eight dates, but only one eligible evaluation market on one qualified day.
The fixed minimum was 500 evaluated markets over seven days. **No model fit,
replay, or profit conclusion** is valid for this experiment.

Preregistration SHA256
`dd4228f586d8d6af3c7d2df60138ef3a6ab652e3810137f2ca458ab738346c1f`;
partial source feature/report SHA256
`dbb48dce11e0dc8969e3a284ebbd95c49f7c60288842636d68f936edd2be20f7` /
`8eb2fa4b9a6df9a865ef58fde16baa76a5c683e900fc28e4b2181241d31cd825`.

## M133/M134: fixed combinations of source forecasts

The economic hypothesis is that value estimates should not depend on one
source alone. On the **identical** M119 July240 and M125 August480 daily
earlier-only folds, reproduce every original common/HL/Lighter replay. Compare
two predeclared, non-fitted combinations of the two independently fit source
models: an equal mixture of full joint states, and a deliberately conservative
component-wise minimum of support and conditional settlement probabilities.
The minimum is not a statistical confidence interval. No change to original
thresholds, modeled fee routes, budget, side comparison, risk, hold-to-receipt
ledger, or abstention default. M134 similarly uses the original frozen July
models, scored only on the fixed August480 matched rows. Results:

| Cohort, modeled fee | Equal-state mixture net / supported / wins | Component-wise minimum net / supported / wins |
|---|---:|---:|
| July daily, cent | -0.29660 / 3 / 0 | -0.19660 / 2 / 0 |
| July daily, centicent | -0.39520 / 38 / 15 | +0.11040 / 21 / 9 |
| August daily, cent | -0.11738 / 3 / 1 | 0 / 0 / 0 |
| August daily, centicent | +0.13430 / 20 / 14 | +0.11030 / 8 / 6 |
| August frozen, cent | -0.19770 / 2 / 0 | -0.09840 / 1 / 0 |
| August frozen, centicent | -0.31010 / 82 / 46 | +0.23310 / 66 / 39 |

The minimum result is small and positive under the centicent assumption across
these overlapping evaluations, but loses its July and frozen August gains
without the biggest winner (-0.6802 and -0.1376 respectively). Every
centicent minimum cohort has a negative worst leave-day-out result. The
cent route loses or makes no trades. The equal-mixture control is likewise
inconsistent. Neither is a reliable improvement over the original source
controls or no-trade. No source/fee/model was selected.

M133/M134 preregistration SHA256
`3a30e9fe52721aa95906ebbdefe3c4e7f0fcb263227835a7ceb8a99f7a608f9f` /
`23d3901c789709340edb5663e615d82f2d73afab5d01128cdc636efcb8fc3e90`;
private output SHA256
`80aafa8a79faa5bed2beeeef01553964761a4e998d6c8c11b5b1b5a3a13c7290`.

```bash
python king_source_ensemble.py --archive-root "$ARCHIVE_ROOT" \
  --july-manifest "$M119_MANIFEST" --july-lighter "$M109_FEATURES" \
  --august-manifest "$M125_MANIFEST" --august-lighter "$M111_FEATURES" \
  --july-report "$M119_REPORT" --august-report "$M125_M126_REPORT" \
  --output "$PRIVATE_REPORT"
```

## M135/M136: coherent budget-specific three-state model

The previous M80 joint-state model was weaker on its original 10-contract
assumptions. The test here is a distinct size-conditioned comparison using the
same fixed standardized multinomial logistic (C=.05, no-support/supported
loss/supported win, at least 20 examples per state, market-balanced weights).
All support labels are recomputed at the M90 inclusive debit cap. Compare
with exact prior daily factorized controls on M119 July and M125 August, and
precommit the same model on M118's later-calendar blocks. There is no
hyperparameter or fee selection. Original full control replays reproduced;
every fold met the fixed class threshold.

Selected aggregate comparisons (net, modeled USD):

| Cohort, source | Cent route factorized → joint | Centicent route factorized → joint |
|---|---:|---:|
| July daily, common | -.09910 → -.02580 | +.7620 → -.1795 |
| July daily, Lighter | +.52745 → +.62495 | +3.1634 → +.6138 |
| July daily, HL | -.39585 → -.39585 | -.3990 → -.7870 |
| August daily, common | 0 → 0 | -.1933 → -.2382 |
| August daily, Lighter | +.08000 → -.11690 | +.1651 → -.0830 |
| August daily, HL | -.35198 → -.52498 | +.2132 → +.1833 |
| Aug23–30, Lighter | +.00150 → -.18930 | -.0795 → +.5607 |
| Sep23–30, Lighter | -.39180 → -.68280 | -.6076 → -.1549 |
| Nov28–Dec2, Lighter | 0 → 0 | -.1492 → +.2829 |

The unchanged later-source direct scenario improved from -$0.8363 to
+$0.6887 across the three disjoint blocks (134 supported, 92 wins; summed
block ledgers). The September block remains negative, the conservative fee
route loses $0.87210, and the original early-calendar controls were generally
stronger. This is **not** robust evidence or promotion qualification.

Preregistration (both M135 and M136) SHA256
`95479e1a46520fe82a5bdb6cb8a836abf39e45e5a1d56d838ed9d10737bcf116`;
private report SHA256
`0063176dd14164890008acf8397df643a115fe1da78fcc14d6415e0c2db91b64`.

```bash
python king_debit_joint_state.py --archive-root "$ARCHIVE_ROOT" \
  --july-manifest "$M119_MANIFEST" --july-lighter "$M109_FEATURES" \
  --august-manifest "$M125_MANIFEST" --august-lighter "$M111_FEATURES" \
  --july-report "$M119_REPORT" --august-report "$M125_M126_REPORT" \
  --later-manifest "$M112_INPUT_MANIFEST" --later-report "$M118_REPORT" \
  --output "$PRIVATE_REPORT"
```
