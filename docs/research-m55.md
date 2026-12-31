# M55 — Fixed M54 opportunity-calibration replication

Economic objective: test whether the apparent settlement value of the M54 480-second ridge transfers without a new fit or threshold adjustment. Compare the fixed ridge, fresh market and no trade on two subsequent historical cohorts that were already examined in KalshiEdge research. No new independent holdout. Original July model fit and calibration (940/190) and earlier 190-row gate selections are reproduced; exact M54 566-row 480s reference is reproduced before reading either later archive. Both cohorts use the same existing paper strategy, reserve, 5pp margin, fee model, sizing and print-support screen; reset the experimental $2,000 paper bankroll per cohort. No actual orders, fills, model promotion, V2 holdout access or protected-label use. Print-supported is not executable depth or guaranteed fill.

| Cohort | Candidate | Supported | Wins | Expected net | Hypothetical net | Fees | Drawdown |
|---|---|---:|---:|---:|---:|---:|---:|
| July 21–31, 1,030 markets | Fixed ridge | 59 | 29 | +40.2827 | -25.00 | 9.40 | 45.38 |
| | Fresh market | 1 | 0 | +0.5018 | -5.18 | 0.18 | 5.18 |
| September 23–30, 759 markets | Fixed ridge | 39 | 19 | +27.65 | -8.45 | 6.25 | 40.15 |
| | Fresh market | 2 | 0 | +1.2747 | -13.31 | 0.31 | 13.31 |
| Each cohort | No trade | 0 | 0 | 0 | 0 | 0 | 0 |

The exact M54 reference was +$15.20 on 32/18 supported/wins. Later ridge loses $33.45 combined across 98 supported and 48 wins; total fees $15.65, combined hypothetical spend $508.45. It predicted +$67.9327 on those supported proposals. Both later cohorts were negative; the apparent M54 gain is not reliable. Separate bankroll resets mean the combined figure is a descriptive sum, not a chronological single-account equity curve. No model selected or promoted. The assumed quantity and historical price proxies are not equivalent to a fractional live stake.

Reproduce using the same private #511 July archive and M54 result from [M54](research-m54.md), and the private July21–31 archive SHA-256 `587f9c92b1845f92aeabc521b1e70d2e96d99135c9c117e973a5a9cc8a38d573`, September23–30 archive SHA-256 `b8556b4c983b4567130b25de74d715e5e4a909d9df6032e283bd02cc08f4f332`. Use the same pinned KalshiEdge research checkout and dependencies. From KingsTrade:

```sh
PYTHONPATH=/private/kalshi-edge/src OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
python -m king_checkpoint_replication --prior /private/july-paired.json \
  --m54-report /private/m54-report.json --july /private/july21-31.json \
  --sept /private/september23-30.json --output /private/m55-report.json
```

Verified result digest `9fc1cbc096347ef6e964b08528f9628098e1ead85bc4e5009a6bd1a697346469`. The shared single-checkpoint replay preserves M54 arithmetic; no data redistributed or network accesses involved.
