# M84: alternate earlier-only calibration calendar

Economic objective: assess whether M83's fixed correction is fragile to an alternate training boundary, without tuning its parameters. Reproduce M83 exactly and verify the report hash, then use the same recipe: earlier fit before July 9, correction-only July 9–12 with verified receipt before July 13 minus 30 minutes, and unchanged frozen model/correction scored July 13–16 and July 17–20. Keep the existing fixed supported positive-margin calibration coverage and regularized lower-only offset, risk and acquisition rules. Compare unchanged baseline, corrected and no trade. No current data or changed model parameters.

These two historical calendars overlap; this is a calendar-sensitivity check, not independent replication, actual fills or proof of profitability. No orders or promotion.

```sh
python king_paired_calendar.py --archive-root /private/archive-root --prior-report /private/m83_reverified.json --output /private/new-report.json
```
