# M121: local foundation forecast versus classical random-walk ablation

Economic objective: distinguish a pretrained forecast's incremental
information from a simple realized-volatility width. Predeclared before
M120 outcomes. Use exactly the same 128 causal 15-second log-price
input sequences, 18-step horizon and matched timestamps. Classical
zero drift means median return 0; q10 and q90 are symmetric at
1.2815515655446004 times sample standard deviation of successive
log-price differences times square root of 18. No parameter tuning.
The model never sees actual future prices within an input window.

Compare common8, explicit14, explicit+naive16 and explicit+Chronos16,
using identical M120 daily receipt-eligible fits, fees and debit cap.
Exact previous tapes must reproduce. The comparison is historical
support-proxy research, no independently held out outcome, actual fill,
promotion or order authorization.

```sh
python -m unittest test_king_chronos_naive_compare test_king_naive_chronos_grid
python king_naive_chronos_grid.py --day 2026-07-01 \
  --manifest /private/day_manifest.json --manifest-sha256 SOURCE_SHA \
  --output /private/new-random-walk.json
python king_chronos_naive_compare.py --archive-root /private/archive \
  --source-grid-manifest /private/m119_input_manifest.json --source-grid-manifest-sha256 GRID_SHA \
  --forecast-manifest /private/m120_forecast_manifest.json --forecast-manifest-sha256 FORECAST_SHA \
  --naive-manifest /private/m121_naive_manifest.json --naive-manifest-sha256 NAIVE_SHA \
  --prior-report /private/m120_verified.json --prior-report-sha256 PRIOR_SHA \
  --output /private/new-report.json
```

## Observed results

All M120 comparator tapes reproduce exactly. Common matched 1,842,
1,193 evaluated. Direct modeled net: common +$0.0895, explicit −$1.0086,
explicit+naive −$1.4035 (79 supported, 34 wins), explicit+Chronos
−$0.0446 (84/38). Conservative: common −$0.0991, explicit −$0.49415,
naive −$1.08819 (11/0), Chronos −$1.46962 (18/2). Neither forecast
augmentation establishes a profitable strategy; the learned forecast
reduced direct losses relative to the simple width comparator but
did not beat the common baseline and was worse under conservative fees.
