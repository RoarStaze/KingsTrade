# M71: causal calendar adaptation of acquisition-conditioned value

Economic objective: establish whether more recent settlement and acquisition evidence improves price-value discrimination after costs, relative to a growing-history incumbent and no entry. The fixed M70 compatible archive and features remain unchanged. Every Monday at midnight UTC the expanding and trailing 60-calendar-day fits use only markets closed before the cutoff with recorded settlement receipts strictly more than 30 minutes before it. Both histories must contain at least 500 matched markets across at least seven days; otherwise both abstain that week. There is no threshold search or winner selection.

Replay retains the fixed hypothetical ten-contract size, fee-inclusive acquisition costs, joint and conditional 5 percentage-point requirements, quarter-Kelly/2% caps, one position at a time, and settlement holding used by the incumbent. Report each previously examined historical partition separately, including unscored coverage, supported intents, wins, net cash, drawdown, diagnostic marginal value and the zero-return no-trade baseline. Public-print support is not a fill, and reused targets are not independent holdouts. This module is research only and cannot authorize orders or promotion.

Run with the previously validated private M70 archives:

```sh
python king_weekly_joint.py --archive-root /private/archive-root --output /private/new-report.json
```
