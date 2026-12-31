# M97: fixed prior-only conditional uncertainty haircut

Economic objective: test whether taking a conservative empirical upper estimate of earlier settlement overconfidence helps four-minute value under a hypothetical direct-centicent $0.10 debit cap. Fix the fit to July 1–7 and correction to July 8–12 with prior receipts strictly before each cutoff minus 30 minutes. Require at least 100 earlier supported positive joint-value diagnostic markets, five UTC days and ten each winning/losing outcomes. Choose one side on predicted net first, then read support only as the conditional calibration label. Use the existing 2,000-day-block resampling method on earlier probability-minus-outcome, and subtract its nonnegative upper endpoint from the uncorrected conditional probability. This is a conservative empirical haircut, not an individual probability guarantee.

Freeze fit and corrections before July 13–16 and July 17–20. Compare baseline, global logit correction, and haircut on identical data with unchanged joint and conditional safety margins, fee and quantity cap, holding, risk and no trade. No parameter selection. Reused July supports are not actual fills or independent holdout evidence. No orders or promotion.

```sh
python king_prior_haircut.py --archive-root /private/archive-root --output /private/new-report.json
```
