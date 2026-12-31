# M105: daily earlier out-of-fit conditional calibration

Economic objective: test whether a fixed updating correction improves the original daily refits using only earlier out-of-fit observed support and settlements. Exactly reproduce M104 first, generating the daily predictions and report in one pass. From each UTC day starting July 13, select prior diagnostic opportunities solely by original estimated value, then use only supported examples with receipt strictly before that midnight minus 30 minutes. Require the original conditional intercept fit minimum 100 supported and valid class coverage and at least five earlier days. Fit the fixed lower-only intercept using the existing method; no retuning.

If either baseline or coefficient prior lacks earlier coverage, abstain in both comparisons for that day. Concatenate all jointly qualified daily scores, replay each uncorrected and corrected variant in a continuous paper ledger with unchanged economic margins, ten-cent modeled cap, risk budget, support and holding. Report qualification, offsets, matched days, P&L, payoff diagnostics, uncertainty and no-trade. All observations are reused historical proxies, not independent outcomes or fills. No real orders or promotion.

```sh
python king_daily_calibration.py --archive-root /private/archive-root --prior-report /private/m104_verified.json --output /private/new-report.json
```
