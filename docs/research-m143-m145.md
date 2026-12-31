# Broad historical cost attribution and direct monetary payoff test

## M143: fees versus forecast-value error

Reconstruct the exact M137 original earlier-only prediction folds and **same**
historical modeled decisions. All per-block and continuous replays match the
original signed report. Calculate the modeled purchase-price notional, fee
and rounding residual, and settlement payout for each existing supported
historical intent. No fee-free strategy or new decision is simulated.

Continuous broad 18,430-market cohort, modeled USD:

| Route / model | Gross before modeled fees | Fees & rounding | Net |
|---|---:|---:|---:|
| cent / factorized | -.46520 | .07000 | -.53520 |
| cent / raw market | -.85520 | .12000 | -.97520 |
| cent / price logistic | -.41366 | .07000 | -.48366 |
| cent / isotonic | -.40770 | .18000 | -.58770 |
| centicent / factorized | -.35040 | .21970 | -.57010 |
| centicent / raw market | -.76650 | .18900 | -.95550 |
| centicent / price logistic | -.56104 | .10726 | -.66830 |
| centicent / isotonic | -.38080 | .20540 | -.58620 |

All eight modeled decision sets **already lose before the modeled fees**.
In the factorized direct-case control, expected net was +1.07025,
the conditional settlement forecast residual was -1.64940, and the
support residual was +.00904, reconciling to -.57010 net. Thus the
historical primary problem in this cohort is the forecast-value
estimate, not fees alone or the modeled support-rate residual.
The fixed price bands are descriptive only; they do not imply a
selection rule or justify any stake or fee-route change. No actual
fills, real P&L, new labels or live actions.

Spec SHA256
`0f6b5c819af9559b0b279c18ee51b3626a56943f880295d06fe020a0f4c783e9`;
private report SHA256
`f29cc47a7856adf9cf1558e713e65e1293c8e774c771724332af15baca2aae76`.

```bash
python king_broad_fee_attribution.py --archive-root "$ARCHIVE_ROOT" \
 --prior-report "$M137_REPORT" --output "$PRIVATE_REPORT"
```

## M144: direct budget-payoff estimation

Apply the unchanged earlier M100 direct budget-scaled Ridge alpha=50
estimator on the broad M137 earlier-only archive and evaluation calendar:
target = historical supported quantity times settlement minus inclusive
debit, divided by the fixed budget (unsupported target zero). Original
eight features and log quantity, market-balanced weights, fixed clipping
to feasible payoff, and original same-fit conditional safety gate.
No threshold or parameter changes. Exact full factorized control replays
were reproduced on every cohort.

| Modeled fee | Factorized supported/wins/net | Direct supported/wins/net |
|---|---:|---:|
| cent | 7/1/-.53520 | 6/1/-.44220 |
| centicent | 77/41/-.57010 | 69/37/-.92240 |

The budget-scaled payoff error improved marginally (cent: 2.4040 to
2.3907; centicent: 1.7992 to 1.7905), but the broad direct-fee net
worsened and both scenarios remained negative. No model proved
profitable. The larger-capacity training set did not change the weak
prior M100 picture.

Spec SHA256
`650809efea46aba5961376adc80459eeb822d254f960c62c3b48cf790aecafde`;
private report SHA256
`d58206b8d57afaa14342dfec39593d08ddc38da60c3562b26660ad7401dbf770`.

```bash
python king_broad_budget.py --archive-root "$ARCHIVE_ROOT" \
 --prior-report "$M137_REPORT" --output "$PRIVATE_REPORT"
```

## M145: earlier-only lower conditional calibration

Given M143's observed conditional settlement overconfidence, apply the
unchanged prior M83/M105 lower-only calibration method to the earlier OOF
predictions from the fixed M137 chronology. At each new block, only earlier
predictions and receipts strictly before that block minus 30 minutes may
contribute. Select the prior positive joint-edge supported example per market
under the original recipe, require original 100 supported/5 prior dates/
10 of each outcome minimum, and use the fixed L2=30 lower-only logit
intercept. Do not raise p or change support, margins, costs, risk, holding
or selection thresholds. Preserve unmodified original raw OOF history
irrespective of correction qualification. No target calibration.

The March initial block is unqualified; all eight later blocks qualify,
15,550 matched markets. Both compared policies share the exact same retained
blocks. Continuous modeled results:

| Fee | Matched base supported/wins/net | Corrected supported/wins/net |
|---|---:|---:|
| cent | 6/1/-.43850 | 3/1/-.14450 |
| centicent | 71/38/-.44640 | 25/9/-1.12840 |

The correction removed some conservative-route losses but worsened the
other route, removing winning opportunities and increasing joint payoff
MSE. No robust economic result or promotion. The data remain historical
support proxies and previously observed targets, not actual fills or
independent evidence.

Spec SHA256
`2253834b20450839b4ed9345a868706e83591730869038a3aedd9615b2ad1f91`;
private report SHA256
`d1a8a34fa92ff2bf9735e5dd0a13266a0dd74c0eb1485ac04aefe913a10f5c82`.

```bash
python king_broad_oof_calibration.py --archive-root "$ARCHIVE_ROOT" \
 --prior-report "$M137_REPORT" --output "$PRIVATE_REPORT"
```
