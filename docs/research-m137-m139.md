# Broad chronological market calibration and settlement prediction (M137–M139)

Research only. All economic comparisons use historical public-print support
proxies and modeled fee assumptions on exact previously authorized normalized
480-second archives. They are not actual fills, personalized financial advice,
fresh independent outcomes or authorization to trade. No actual orders and no
production or prospective-lock changes.

## M137: simple monotone calibration

The economic objective was to test if a lower-variance estimate of supported
settlement odds identifies better historical value than the rich conditional
model. Nine fixed evaluation blocks (March through November, with gaps)
contained 18,430 markets from the original eleven M70 archive pieces. Fit on
earlier settled rows only, strictly before each evaluation block's start minus
30 minutes. No target recalibration or hyperparameter selection. Compare full
8-feature factorized incumbent, raw market logit/sigmoid, one-input standardized
conditional logistic, and increasing isotonic supported-win calibration.
Market weights and support classifier follow prior M90 factorized recipe.
Both fee routes, original inclusive budget, risk/margins, settlement holding,
and no-trade comparator are unchanged.

Continuous chronological historical replay:

| Fee route / model | Supported | Wins | Net | Spend | Drawdown | Net without largest winner |
|---|---:|---:|---:|---:|---:|---:|
| cent / factorized | 7 | 1 | -.53520 | .68520 | .53520 | -.58820 |
| cent / raw market | 12 | 1 | -.97520 | 1.17520 | .97520 | -1.07920 |
| cent / price logistic | 7 | 1 | -.48366 | .68366 | .49366 | -.58766 |
| cent / isotonic | 18 | 5 | -.58770 | 1.76770 | .69950 | -.84770 |
| centicent / factorized | 77 | 41 | -.57010 | 7.47010 | .88170 | -.90030 |
| centicent / raw market | 52 | 19 | -.95550 | 5.05550 | 1.26520 | -1.28570 |
| centicent / price logistic | 30 | 12 | -.66830 | 2.91830 | .96570 | -.81910 |
| centicent / isotonic | 53 | 21 | -.58620 | 5.17620 | 1.06940 | -.86620 |

Every model lost money across the broad set under the modeled fees. The
factorized control retained the best supported-win Brier and joint payoff MSE
among these variants on both routes. No alternative qualifies, and the
original control itself does not demonstrate profitability. Abstention
is a valid benchmark, not a claim of profit.

Preregistration SHA256
`23c8fbcebf01b1b7f180d945b79ce24d13238c9d51b5a45253b7ea1843caf622`;
private report SHA256
`7babf4b99891bc8c01c77a67c4f50b051eb1a0687464fdbd40bd06bdb544c963`.

```bash
python king_monotone_price.py --archive-root "$ARCHIVE_ROOT" --output "$PRIVATE_REPORT"
```

## M138: broad complementary outcome/support factorization

Use the same earlier-only broad 480-second archive and settlement receipts.
The M129 reverse factorization estimates P(S|W) and P(S|not W) from earlier
budget-specific support outcomes, separately from the one complementary
unconditional market settlement estimate. Compare raw market logit, fitted
price-only unconditional logistic, and full common-feature unconditional
logistic with identical conditional support models. This separates all-market
directional skill from value on supported contracts. The M137 factorized
replay was reproduced exactly.

| Modeled fee / variant | Direction accuracy | Brier (unconditional) | Supported / wins | Modeled net |
|---|---:|---:|---:|---:|
| cent / raw reverse | 76.3939% | .160512 | 11 / 1 | -.87550 |
| cent / price reverse | 76.3884% | .160540 | 12 / 1 | -.97226 |
| cent / full reverse | 76.3124% | .161067 | 98 / 34 | -3.07470 |
| centicent / raw reverse | 76.4297% | .160275 | 45 / 17 | -1.07000 |
| centicent / price reverse | 76.4189% | .160306 | 51 / 20 | -1.07100 |
| centicent / full reverse | 76.3375% | .160848 | 382 / 189 | -2.29070 |

The factorized control remained negative (-.5352 and -.5701 respectively).
The full reverse model generated substantially more supported opportunities,
but both its raw market accuracy comparison and modeled after-fee returns were
worse. The price-only calibration also did not improve the matched raw
market baseline. There were 18,402 markets with sized opportunities under
the cent route and 18,430 under centicent; directional comparisons use
the same rows within a fee route. No model was promoted.

Preregistration SHA256
`8bd390f72dc94beeb904c34d97bc5075f1dadb84612c5f9622cd12cba9eb3664`;
private report SHA256
`c688e416866bef5376f76513b474351a3564adebbf3138b669b5b5a3664b65a3`.

```bash
python king_broad_reverse.py --archive-root "$ARCHIVE_ROOT" \
 --prior-report "$M137_REPORT" --output "$PRIVATE_REPORT"
```

## M139: fixed shallow nonlinear unconditional predictor

One predeclared low-capacity histogram gradient boosting classifier
(100 iterations, depth 2, at most four leaves, min leaf 100, learning rate
.05, L2 10, no internal early stopping, seed 42) predicts complementary YES
outcome probabilities using all earlier market-level features. Same M138
earlier-only blocks and the same earlier-fit outcome-conditional support
models. No target tuning. Reproduce both raw and full logistic reverse
control replays.

| Modeled fee | Nonlinear all-market accuracy | Brier | Supported / wins | Net |
|---|---:|---:|---:|---:|
| cent | 76.1711% | .161373 | 84 / 12 | -3.46781 |
| centicent | 76.2018% | .161132 | 238 / 73 | -6.99720 |

The nonlinear predictor had worse unconditional accuracy and Brier than the
fresh market odds under either fee scenario and worse modeled net than the
raw/full reverse controls. The matched raw-market accuracy was 76.3939%
and 76.4297%, respectively. Nonlinearity did not fix the observed lack of
economic value. No model passed promotion.

Preregistration SHA256
`86da4339be407096f6171e923fbad6355f3a5d845908bd6a19bdbe95127acf1e`;
private report SHA256
`ab7227c176762c9f548e64d73f39b06ab0ed8fd8301621ae77e2d4dc7fa6e9dd`.

```bash
python king_broad_nonlinear.py --archive-root "$ARCHIVE_ROOT" \
 --prior-report "$M138_REPORT" --prior-sha256 "$M138_REPORT_SHA" \
 --output "$PRIVATE_REPORT"
```
