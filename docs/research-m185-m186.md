# M185–M186: archived contract displacement and acquisition support

The King's disclosed objective is fee-inclusive expected settlement value, not
a direction quota. These are fixed historical research ablations on the already
examined February/March normalized archives (5,422 distinct normalized markets;
5,418 with matched original print options; 45 evaluation dates). No live trading,
model promotion, new source collection, independent final holdout or actual
fills. Both original M90 all-inclusive $0.10 debit fee scenarios and its fixed
margin, bankroll, one-position and hold-to-settlement logic are unchanged.

Inputs and chronology: M182 signed inputs and cohorts; exact M183 raw/intercept
comparators. Original KalshiEdge PR #526
`src/kalshi_edge/bootstrap/public_btc480_multiscale_flow.py` defines the 15/30/60s
strictly pre-checkpoint features. Every fit uses earlier close and settlement
receipt with a 30-minute receipt purge. The source cohort is hash checked. The
subsequent public print tape is support evidence only, not an acquired fill or
an inference input. These archives were reused: uncertainty intervals are
descriptive and not fresh independent proof.

## M185: prior-volume-weighted price displacement

The predecision 15s/60s YES VWAP minus fresh YES quote (flow 0/16) was tested
one at a time using the fixed unit market logit + regularized single-feature
anchor, rather than previous last-minus-first momentum. Support heads unchanged.
Both raw and intercept economic and forecast records exactly reproduced.

| Fee scenario | Forecast | Accuracy | Brier | Supported / wins | Net |
|---|---|---:|---:|---:|---:|
| direct centicent | raw | 74.6533% | .166275 | 2 / 0 | -$0.1924 |
| direct centicent | intercept | 74.6772% | .166545 | 1 / 0 | -$0.0962 |
| direct centicent | 15s displacement | 74.8446% | .166479 | 1 / 0 | -$0.0962 |
| direct centicent | 60s displacement | 74.5576% | .166618 | 2 / 0 | -$0.1927 |
| cent | raw | 74.4881% | .167293 | 1 / 0 | -$0.0982 |
| cent | intercept | 74.5363% | .167590 | 1 / 0 | -$0.0982 |
| cent | 15s displacement | 74.6326% | .167526 | 1 / 0 | -$0.0982 |
| cent | 60s displacement | 74.4640% | .167661 | 1 / 0 | -$0.0982 |

The direct 15s anchor adds seven directional hits relative to intercept out of
4,182 forecasts. Its paired accuracy interval is -0.0713 to +0.4053 percentage
points, and paired Brier difference interval crosses zero. Raw Brier is better
than either displacement variant. Neither has positive simulated net.

## M186: acquisition support given the outcome

Keep the original fresh market probability unchanged. Add one 60s causal
trade feature to each separate support-given-win/loss ridge head: log1p
executed quantity (flow 18) or volume-weighted price standard deviation
(flow 21). Same side and market weights, fixed regularization, no threshold
sweep. Reproduce M185 raw replay exactly before comparing.

| Fee scenario | Model | Support Brier | Joint net MSE | Supported / wins | Net |
|---|---|---:|---:|---:|---:|
| direct centicent | raw | .112354 | .143406 | 2 / 0 | -$0.1924 |
| direct centicent | volume | .109990 | .143408 | 1 / 0 | -$0.0962 |
| direct centicent | dispersion | .112548 | .143410 | 1 / 0 | -$0.0962 |
| cent | raw | .111100 | .144590 | 1 / 0 | -$0.0982 |
| cent | volume | .108652 | .144586 | 1 / 0 | -$0.0982 |
| cent | dispersion | .111365 | .144595 | 1 / 0 | -$0.0982 |

Volume helps predict the print-support proxy, but not fee-inclusive expected
net accuracy materially; paired day-block net-error intervals span zero.
Avoiding one modeled loss is not proof of profitable opportunity selection.
No-trade's modeled $0 beats every tested candidate in both routes.

## Reproduce privately

Use the two exact earlier authorized normalized archives and prior reports.
Never place inputs or detailed private replay outputs in source control.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_vwap_displacement.py \
 --archive-root /private/archive --m182-report /private/m182_verified.json \
 --m183-report /private/m183_verified.json --output /private/m185_new.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_support_intensity.py \
 --archive-root /private/archive --m182-report /private/m182_verified.json \
 --m185-report /private/m185_new.json --output /private/m186_new.json
python -m unittest test_king_vwap_displacement test_king_support_intensity -v
```

Verified reports: M185 SHA-256
`47aa0a4fd4626ae29db61e135846dbcf9782897c6d47917f358d1fc114a82e64`;
M186 SHA-256
`725d208281203528c143fa821aeb8a47bbfa90dc2f17d70c356a1e2675aa075e`.
M185 and M186 are rejected as profit improvements. Production behavior unchanged.
