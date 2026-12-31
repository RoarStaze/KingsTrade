# M85: frozen corrected four-minute cost stress

Economic objective: estimate fragility of the M83/M84 improved modeled returns without changing their original intents or support screens. Verify exact prior report digests, reproduce both reports and original earlier fits, then reconcile each unchanged original/corrected intent tape's count, support, wins, net, expected and spend.

Separately for each calendar/block, use M76's fixed 0, 1, 3 and 5 cent additional cost per supported unit. Include all market days in daily totals and leave-one-day-out range; provide exploratory day-block intervals only with at least five days. Extra cost is payoff-only stress, not a new executable quote or fill assumption. The two calendars overlap and no aggregate across them is independent. Neither these historical support assumptions nor their cost stress authorize an actual trade or promotion.

```sh
python king_corrected_stress.py --archive-root /private/archive-root --m83-report /private/m83_reverified.json --m84-report /private/m84_reverified.json --output /private/new-report.json
```
