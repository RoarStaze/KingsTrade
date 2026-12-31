# M123: local forecast sanity check against derivative-source price

Economic research companion only. This is not a test of authoritative
Kalshi settlement, win rate, or P&L. After fixed forecast grids are
generated, compare model and classical random walk quantile errors on
the same validated public BTC derivative-source prices as of each
contract close. The actual source event and block clocks must
precede the close, max price age 30 seconds; the reference price is
the same input endpoint 270 seconds before close. Compare actual
log return in basis points to median/quantile forecasts. The
predeclared simple directional baseline is the sign of the final
15-second observed input return, ties abstain. The zero-drift model
does not make a directional prediction.

Report median MAE, pinball loss, interval coverage, matched
nonzero directional comparisons and date-block paired MAE
difference. The model's forecast target is the independent
derivative market, not BRTI or guaranteed settlement. This
diagnostic cannot authorize trading.

```sh
python -m unittest test_king_chronos_price_sanity
python king_chronos_price_sanity.py --source-grid-manifest /private/m119_input_manifest.json \
  --source-grid-manifest-sha256 GRID_SHA --forecast-manifest /private/m120_forecast_manifest.json \
  --forecast-manifest-sha256 FORECAST_SHA --naive-manifest /private/m121_naive_manifest.json \
  --naive-manifest-sha256 NAIVE_SHA --output /private/new-report.json
```

## Observed result

1,899 matched derivative-price outcomes. Chronos median MAE 6.6753 bps
vs zero-drift 6.4360 bps; paired difference +0.2393 bps (exploratory day
block interval +0.1459 to +0.3484, higher worse). Mean pinball loss 2.3124
vs 2.1667 bps. 10–90 coverage 80.20% vs 82.89%. Chronos nonzero directional
forecast: 916/1,824 correct (50.22%); on the 1,499 paired nonzero contexts,
Chronos 744 vs fixed recent momentum 758 correct. This independent local
foundation model did not outperform the classical baseline on this
derivative-price measurement. No claim for official settlement or P&L
can be made from these diagnostic statistics.
