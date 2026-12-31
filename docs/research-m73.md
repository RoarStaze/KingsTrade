# M73: common predecision dynamics in joint value

Economic objective: test whether market microstructure and multiscale BTC dynamics add acquisition-conditioned settlement value, compared to the original M70 eight-feature model and abstention. The common 28-field source schema is defined by KalshiEdge's historical normalized quote and one-second BTC features. Augment the previous eight features with signed lagged quote trend, unsigned quote spread and dispersion, log print count and price dispersion, two realized-volatility ratios relative to the preceding 900-second history, three signed volatility-normalized log returns (30, 120 and 300 seconds), and signed taker-flow imbalances (5, 30 and 60 seconds). The volatility ratios are capped at five; normalized returns at eight in absolute value. All source features precede the original decision checkpoint. Side sign is applied to directional features only.

Use identical pre-August fit markets, fixed market-balanced regularization, original conditional/joint net margins, fixed ten-contract paper sizing and receipt-based holding. No model sweep or selection on the four previously observed partitions. Report identical cohort counts, conditional/support probability error, paired payoff MSE with UTC-day interval, supported paper entries, net return, drawdown and diagnostic positive unit margin. Later public trades screen support but are not fills. No real orders, independent holdout or live promotion.

```sh
python king_common_dynamics.py --archive-root /private/archive-root --output /private/new-report.json
```
