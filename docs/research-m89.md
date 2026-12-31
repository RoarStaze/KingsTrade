# M89: fixed fractional-quantity acquisition-conditioned research

Economic objective: simulate the four-minute conditional strategy at a fixed hypothetical 0.1-contract size without using ten-contract support estimates. Use the original July paired observations and M83/M84 calendar, recompute fee-inclusive unit cost and subsequent same-price print quantity support for 0.1, and fit the same earlier support/conditional models and lower-only correction. Keep the original joint and conditional five-point safety, fractional bankroll cap, one intent and settlement holding.

The [official fee schedule effective July 7, 2026](https://kalshi.com/docs/kalshi-fee-schedule.pdf), accessed December 31, 2026, describes the standard taker quadratic fee with multiplier one by default and total debit rounded upward to a centicent ($0.0001). Use this as a conditional direct-account scenario; separately retain the older conservative whole-cent fee model. Actual account fee, series-specific applicability, execution price and fractional eligibility are not verified by this research. No inference of current executable quotes, fills or settlement account reconciliation.

Compare baseline and frozen earlier correction against no trade on each identical later cohort. If prior calibration support fails, do not invent a correction. Overlapping July targets are not an independent replication, and no orders or promotion occur.

```sh
python king_size_aware.py --archive-root /private/archive-root --output /private/new-report.json
```
