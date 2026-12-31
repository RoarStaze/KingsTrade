# M120: local synthetic-pretrained short-horizon forecast value covariate

Economic objective: test whether a new foundation forecast adds useful
settlement-value information beyond the same causal BTC trade-flow
features, with the actual selection rule and both fee assumptions fixed.
This is not TimeGPT. The TimeGPT SDK requires an online forecasting
service and API credentials; this experiment uses a freely available,
synthetic-only, Apache-2.0 [Chronos-3-synth-tiny](https://huggingface.co/amazon/chronos-3-synth-tiny)
model locally, no external inference, payment, or transfer of the user's
market data. The model card states synthetic-only pretraining.

Pin model revision 93409134b8e43dc29d3c3db93f762eba2dc19b56 and private
file manifest SHA 8838cd2ac81424873dc8d934cc768e623bc1796bb355bdcccb92c293527cb4cc.
Official CPU wheel torch 2.16.0+cpu, chronos-forecasting 3.0.0, transformers
5.27.1, accelerate 1.16.0. The model safetensors file is SHA
35d8fe88bbbe1e0e48ff32dafc9b1934daf24fb50c844c852b7d250cc10dea73
and 49,500,804 bytes. Download weights/config/model card separately into
a private directory; do not place weights in the repository.

Each local input is 128 causal 15-second samples of explicit BTC source
trade prices, normalized as log price relative to the last input in
basis points. At a four-minute checkpoint the last grid endpoint is
270 seconds before close, i.e. before the 17-second source guard.
Strictly before each input endpoint both event and block availability
clocks must have arrived; max age 30 seconds. Predict 18 steps to the
contract close with frozen model, q10/q50/q90. These forecast derivative
price, not authoritative settlement. Disable Chronos' default cross
learning to prevent later market contexts conditioning earlier windows;
each day verifies batched vs single-series first forecast parity.
July 1 pilot: 96/96 valid forecasts, isolated/batched max absolute
difference 0.0000019073486328125 bps; repeated repository extraction
exactly reproduced all quantiles. No settlement labels read for inference.

Test candidate: common8, explicit14 and explicit+Chronos16 (side-signed
median and nonnegative width), fixed model fits and both fee conditions,
same matched historical markets and earlier-only dates. No orders or
unvalidated model promotion.

```sh
# In a separate venv; use official CPU torch wheel and pinned dependencies.
pip install 'torch==2.16.0+cpu' --index-url https://download.pytorch.org/whl/cpu
pip install 'chronos-forecasting==3.0.0' 'transformers==5.27.1' 'accelerate==1.16.0'
python -m unittest test_king_chronos_value_compare test_king_local_chronos_grid
python king_local_chronos_grid.py --day 2026-07-01 \
  --manifest /private/day_manifest.json --manifest-sha256 SOURCE_SHA \
  --model /private/chronos-3-synth-tiny --model-sha256 MODEL_SHA \
  --output /private/new-quantiles.json
python king_chronos_value_compare.py --archive-root /private/archive \
  --source-grid-manifest /private/source_manifest.json --source-grid-manifest-sha256 SOURCE_GRID_SHA \
  --forecast-manifest /private/forecast_manifest.json --forecast-manifest-sha256 FORECAST_SHA \
  --output /private/new-report.json
```

## Observed historical economics

Local CPU inference produced 1,899/1,920 causal forecast windows over
20 dates (mean measured inference plus model load 3.727 s/day; maximum
isolated/batch difference 0.00001145 bps). On 1,842 matched candidate
markets, 1,193 scored across 13 qualified dates. Direct-fee common
baseline +$0.0895 (39 supported, 22 wins), explicit trade-flow −$1.0086
(72/32), explicit+Chronos −$0.0446 (84/38, −$1.1449 sans largest win).
Conservative-fee common −$0.0991, explicit −$0.49415, Chronos −$1.46962
(18/2). The forecast feature reduced losses relative to explicit-only
under direct fees, but did not beat common baseline and hurt conservative
execution. Reject it as a profitable candidate; no live promotion.
