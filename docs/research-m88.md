# M88: frozen corrected four-minute quantity and fee sensitivity

Economic objective: establish whether the positive historical ten-contract price-value result survives small fractional quantities and modeled fee rounding. Reproduce the exact M83/M84 reports and corrected intent tapes before any sensitivity comparison. Preserve their selected side, price, timing, settlement labels and model probabilities. On those frozen intents compare 0.1, 1 and 10 contracts under the original cent-rounded per-order fee model and unrounded quadratic fee sensitivity. Neither assumes the user's actual account fee treatment.

Report both original supported-intent net/spend and separate smaller-size public-print quantity re-screen at the same price. Re-screening can change support and therefore is **not** a new chronological bankroll replay, actual displayed depth, partial fill or live acquisition. Report how many frozen intents pass the original 5-point modeled probability requirements at each cost, using their original ten-contract support probabilities as a diagnostic, not a smaller-size supply model. The original ten-contract rounded case must reconcile exactly. Reset calendars separately; overlapping July results are not independent and do not authorize any live order.

```sh
python king_corrected_size.py --archive-root /private/archive-root --m83-report /private/m83_reverified.json --m84-report /private/m84_reverified.json --output /private/new-report.json
```
