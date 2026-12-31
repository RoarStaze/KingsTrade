# M98: fixed earlier multi-horizon transfer

Economic objective: address the small four-minute fit population without pretending older eight-minute outcomes are at the target horizon. Use the exact M70 February–June public-print historical archives (only closes before July 1 with settlement receipt strictly before July 1 minus 30 minutes) as earlier auxiliary inputs. Verify source digests, common feature schema, market uniqueness and non-overlap with July paired markets. Recompute identical ten-cent debit-cap unit cost and proposed-quantity public-print support for each. Fit a single regularized support and conditional model using the same eight common inputs plus horizon indicator and its interaction with signed fresh logit and cost. Give each horizon half the total target-horizon market weight, distributing within each market; the standardizer and classifier both use these weights. For conditional fit, use only supported proposals and the target supported-market mass. No tuning.

The baseline is the M90 four-minute-only model. Score only the original four-minute targets, using fixed earlier-only calibration offsets and original margins, per-unit edge, cap, receipt hold and no-trade comparator. Auxiliary 480-second rows are earlier information, not 240-second support evidence. Reused outcomes are not independent, actual fills or orders; no promotion.

```sh
python king_transfer.py --archive-root /private/archive-root --output /private/new-report.json
```
