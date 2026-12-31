# M77: causal expanding two-checkpoint comparison

Economic objective: check whether M75's fixed price-value method is stable across alternate earlier fit boundaries rather than choosing a profitable historical training window. The three chronological July blocks start July 8, 12 and 16 UTC, ending July 12, 16 and 21 respectively. Every fit uses only paired markets closed before its cutoff with actual settlement receipt strictly before the cutoff minus 30 minutes. Require at least 500 matched training markets across seven UTC calendar days and at least 200 target markets across four days; otherwise abstain.

Keep horizon-specific M75 support and conditional outcome fitting, input features, margins, fee reserve, position cap, no retry and settlement receipt holding unchanged. Compare 480-only, 240-only, chronological first qualifying intent and no trade on the same targets, with each partition independently reset. Report supported wins, net payoff, drawdown, diagnostic calibration and completeness. These are reused historical cohorts, not an independent holdout or actual acquisition. No promotion or orders.

```sh
python king_paired_walkforward.py --archive-root /private/archive-root --output /private/new-report.json
```
