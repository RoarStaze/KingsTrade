# M56 — All-minute quote-only economic calibration

Economic objective: determine if market prices alone, conservatively aligned in time and calibrated from prior outcomes, identify fee-inclusive price-versus-value discrepancies without BTC directional signals. The archived M24 synchronized rows and M28 horizon candles provide 6,499 market IDs and 103,162 raw candle rows. All market closes and receipts precede December 3, 2026 UTC. Original artifacts are already observed research, not a new holdout. A fixed 15-minute settlement embargo leaves 3,511 training, 1,327 November 1–14 validation and 1,659 November 15–December 2 later markets; 71,409 eligible decision windows within the 12–2 minute horizon. Two earlier completed candle ends (decision minus 60 and 120 seconds) determine features and the hypothetical entry price. A subsequent candle ending one minute after the decision can screen support only, not drive choice. Candle intervals are not verified publication receipts; the lag is a conservative proxy, not proof of actual availability.

Compare fresh historical lagged market midpoint, a side-symmetric regularized logit price correction, and a side-symmetric correction adding time-to-close, prior midpoint change, and spread interaction. Market-balanced weights (each market contributes one total weight), fixed L2 penalty, no model or margin sweep, no directional filter. Existing paper candidate logic (both sides, 5pp hurdle, 2%/quarter-Kelly cap, max 10 contracts, $2,000 initial paper balance) is unchanged. First intent only, no retry; unknown future candle is not zero support. One/three-cent reserve and subsequent best/worst quote condition, never claimed as actual executable ask or fill evidence. No real orders, live changes, protected holdout access or promotion.

| Model | Validation market-weighted Brier | Later observed Brier | Later max estimated net per contract, 1c reserve | Later positive after-cost quote sides |
|---|---:|---:|---:|---:|
| Lagged market | 0.1627943 | 0.1653571 | -0.01150 | 0 |
| Symmetric price | 0.1628278 | 0.1654250 | -0.00963 | 0 |
| Symmetric price/path | 0.1627917 | 0.1654312 | -0.00344 | 0 |

No proposals in any of 24 validation and later scenario/model combinations. In validation even the largest estimated margin among the most flexible model's 28,591 fee-eligible hypothetical side quotes was negative (-0.00222); similarly none of 35,632 later fee-eligible side quotes showed positive estimated margin after the exact ten-contract modeled fee and one-cent reserve. This diagnostic is not a confidence bound or evidence of universal market efficiency. All stress cases tie no trade ($0). Calibration shifts are small; quote-only corrections as tested furnish no economic edge. Do not weaken the original hurdle to force trades. Focus subsequent research on distinct external information and genuine acquisition evidence rather than these same price calibrators.

Reproduce from the archived GitHub Actions artifacts `synchronized-research-report` (run 46863989248) and `horizon-research-report` (run 46887535112). Authorized private input files `synchronized_rows.json` SHA-256 `368b823bd4dde3566b54af94faa61cc113be33dfc150d5b53e82cf322676a7ae`, `horizon_quotes.json` SHA-256 `90613d2e7a3c39e31355707be64226120d33cb2a05c109232b7f463d1551e53a`. From KingsTrade using pinned research dependencies:

```sh
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 python -m king_quote_calibration \
  --rows /private/synchronized_rows.json --quotes /private/horizon_quotes.json \
  --output /private/m56-report.json
```

Verified report digest `d2e07870a60f7cca043326580bf7945e95329e6d92a825f48a5ee7259bbc9fe8`. Offline only, no raw data redistributed.
