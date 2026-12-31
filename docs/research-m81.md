# M81: conditional market-prior anchor

Economic objective: assess whether using the fresh side-market logit as a prior reduces unsupported settlement optimism while preserving genuine price-value discrepancies. Only supported earlier examples train the conditional win model. Standardize the same eight predecision inputs with per-market supported weights and fit a fixed intercept plus linear correction to the market-logit offset, regularized with L2 penalty 30. Require at least 40 supported examples and ten of each label. Keep the support model unchanged. No tuning on later outcomes or new model selection.

Reuse the same fixed earlier training and five original/expanding comparison blocks of M80, both horizons and first eligible intent, invariant 5-point joint and conditional margins, fixed capped ten-contract budget and settlement receipt holding. Compare fees-inclusive supported historical P&L, calibration, drawdown, diagnostics and no trade. Reused observed market outcomes, public support is not actual acquisition; no orders or promotion.

```sh
python king_paired_anchor.py --archive-root /private/archive-root --output /private/new-report.json
```
