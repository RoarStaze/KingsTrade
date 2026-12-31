# M92: predeclared earlier-only two-price-group correction

Economic objective: determine if a single conditional probability correction is overly restrictive for lower-priced contracts in the hypothetical ten-cent all-inclusive direct fee scenario. Use M90's original four-minute size-aware earlier models and same frozen calibration calendars. Select positive modeled joint-value calibration opportunities before support is observed. Fit the original earlier-only nonpositive global intercept. Independently try the exact same minimum sample/day/class requirements and regularization on two fixed groups, price below .30 or at least .30. An eligible group offset shrinks toward global by n/(n+100); insufficient groups use global. Never increase above the uncorrected conditional probability.

Compare unchanged baseline, global correction and group correction, preserving original fees, quantity, support, five-point economic gates, holding and no trade. Grouping is not a price filter, no threshold selection is performed, and prior/win conditions remain unchanged. Previously examined overlapping outcomes are not independent evidence or actual fills; no live orders or promotion.

```sh
python king_price_calibration.py --archive-root /private/archive-root --output /private/new-report.json
```
