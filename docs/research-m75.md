# M75: two-checkpoint acquisition-conditioned value

Economic objective: test whether the original fixed economic rules can find value at more than one checkpoint, instead of enforcing a directional forecast deadline. Use exactly the private verified paired July archive and M66's chronological training/validation/later boundaries and receipt embargo. Train two fixed horizon-specific versions of the eight-feature support and conditional settlement models, standardizing the structural gap for 480 vs 240 seconds. Both use the same prior fit dates, market-balanced weights and regularization. Require matched paired rows and minimum day/market coverage before fitting.

On the same matched later markets compare 480-only, 240-only and first qualifying opportunity across 480 then 240. Both sides remain eligible, with original one-cent reserve, ten-contract hypothetical support and fee accounting, 5-point joint/conditional thresholds, quarter-Kelly/2% risk budget and holding to settlement receipt. No second proposal after a first intent even if unsupported, and no use of later information when choosing early. Report supported counts, win counts, net cash, drawdown, daily P&L, expected joint value and which checkpoint produced each intent, alongside no trade. Diagnostic positive unit margins are not trade rules.

Reused historical outcomes, public-print support is not an actual fill; no independent holdout, live order or promotion. Do not publish private archives or reports.

```sh
python king_paired_joint.py --archive-root /private/archive-root --output /private/new-report.json
```
