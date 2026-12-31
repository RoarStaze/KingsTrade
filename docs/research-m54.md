# M54 — First-opportunity versus fixed-checkpoint economic attribution

**Economic objective:** test whether evaluating more decision checkpoints actually improves fee-inclusive settlement P&L, rather than directional accuracy. This is a research-only comparison of existing paper rules, not a live strategy or a reproduction of the King's undisclosed signal.

The existing cumulative paper report shows $128.70 simulated loss across 219 trades (83 wins); the separate M53 archived report qualified zero of 18 policies across 671 historical first-trigger windows. No forward-v2 holdout labels were read or used for fitting or policy selection. M54 instead uses the already examined July 1–20, 2026 KalshiEdge paired historical archive, exclusively before the protected interval. It refits the pinned #511 models on their original 940 train / 190 calibration rows and reproduces the original prior gate selections, then compares the 190 gate and 566 previously examined later rows. There is **no new independent test**.

All cases reuse KingsTrade's existing 5pp paper margin, 2%/quarter-Kelly cap, initial $2,000 paper bankroll and ten-contract maximum. At each eligible checkpoint use only the last five-second precheckpoint prints as indicative prices plus the existing one-cent reserve and modeled rounded fee. Evaluate both available sides. For a first-opportunity comparison, evaluate the 480s checkpoint then the 240s checkpoint only if no earlier proposed entry; an unsupported earlier proposal is never retried. Check subsequent same-side public print quantity at or below the hypothetical limit; it is not displayed depth, queue priority, fill or executable ask evidence. Hold supported paper positions to settlement, release on label receipt. No hindsight-best timing, quota, confidence filter, early selling or martingale. Fixed models, no threshold tuning, no trading orders.

## Results (hypothetical USD, print-supported, 10-contract paper scenario)

| Model | Gate 480s | Later observed 480s | Later observed 240s | Later observed first |
|---|---:|---:|---:|---:|
| Fresh market VWAP | 0.00 | 0.00 | -6.69 | -6.69 |
| Calibrated market | 0.00 | +17.90 | -7.94 | +9.96 |
| Interaction ridge | +16.93 | +15.20 | -17.473 | -16.713 |
| Structural | 0.00 | +15.09 | -0.39 | +13.19 |
| No trade | 0.00 | 0.00 | 0.00 | 0.00 |

Ridge's 480s gate had 15 supported proposals, 10 wins and one positive day; its later observed portion had 32 supported, 18 wins, $164.80 assumed spend, $4.90 fees and $9.91 drawdown. First-opportunity ridge had 93 supported, 44 wins, $452.713 spend, $13.80 fees, $30.07 drawdown, and $75.3057 expected supported P&L versus -$16.713 modeled realized settlement P&L. Structural and calibrated market had no 480s gate trades. None demonstrates robust independent profitability; no candidate was selected or promoted. The hypothetical size differs from a small fractional-stake account.

## Reproduce

Use the original private normalized July archive (SHA-256 `da042fe37c87478c21a41b1da56b436c429fc7bd3996d35679f875f76fc75fc7`). It is not bundled or redistributed. Use a separate verified KalshiEdge checkout containing the previously verified #511 `public_btc_horizons.py` (`c49a7c02c3540fcc33fc66545204eedcbc100099496db8df9a8b6c4501f34da8`) and `public_btc480_economic.py` (`22a11dcf2e964c37435a1e92f02ec2e1950290a17bab3c273a224e4109b4abc7`) with its pinned research dependencies. From KingsTrade:

```sh
PYTHONPATH=/private/kalshi-edge/src OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
python -m king_checkpoint_replay --archive /private/july-paired.json \
  --output /private/m54-report.json
```

Verified report SHA-256 `d0319217d62f0d4e82d47fb2d6f9a510d455e1ca0594e99b1b47438f28a327f6`. No public raw data; no dependence on laptop, forward-v2 state or credentials. Preserve existing paper and protected forward workflows.
