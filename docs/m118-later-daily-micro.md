# M118: daily adaptation on the three later frozen-stress blocks

Economic objective: test whether daily updating restores the value edge
after the fixed August-trained model underperformed over a different
calendar. Reproduce each M112 frozen comparison exactly. Every subsequent
day, refit the two fixed models using earlier matched markets only, with
the same settlement-receipt purge, 5pp value margins, cost cap and fee
scenarios. All three fixed dates and matched rows are retained; no outcome
selection. Ledgers run continuously inside each separate date block,
matching M112.

Direct scenario external net after modeled fees:
* Aug23–30: 18 supported, 10 wins, -$0.0795.
* Sep23–30: 45 supported, 25 wins, -$0.6076.
* Nov28–Dec2: 10 supported, 6 wins, -$0.1492.

The expanding external model totaled -$0.8363 versus the frozen external
-$0.2721; the daily common model totaled -$0.5077. Conservative external
+$0.0015, -$0.3918, and zero, also weaker than frozen. The daily update
does not rescue the strategy across these later historical blocks.
Reject as a reliable improvement. No actual fills, new independent
holdout, orders, or live promotion.

```sh
python -m unittest test_king_later_daily_micro
python king_later_daily_micro.py --archive-root /private/archive \
  --input-manifest /private/m112_input_manifest.json --input-manifest-sha256 MANIFEST_SHA \
  --prior-report /private/m112_verified.json --prior-report-sha256 REPORT_SHA \
  --output /private/new-report.json
```
