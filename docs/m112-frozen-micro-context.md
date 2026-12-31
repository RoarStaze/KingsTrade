# M112: frozen August-trained trade-flow recipe across later calendars

Economic objective: test whether the August eight-minute value model
continues earning on three later historical blocks without fitting to
their outcomes. Fit both common and independent trade-flow versions
using 1,888 earlier matched August markets whose verified settlement
receipts precede August 23 minus 30 minutes. Fixed M90 fee/debit and
value margins, no retuning, no early exit, and no-trade comparator.
Source files are independently verified public archive projections,
same M106/M107 clock and identity checks. Sources cover August 23–30,
September 23–30 and November 28–December 2 only, with preceding source
warmup. These labels were used in earlier research, not untouched holdouts.

On the modeled direct route, independent external signal:
* Aug: 20 supported, 11 wins, -$0.2114 (755 matched).
* Sep: 17 supported, 9 wins, -$0.2506 (759 matched).
* Nov: 15 supported, 10 wins, +$0.1899 (480 matched).

Total direct modeled net -$0.2721 across separate block ledgers. Common
baseline -$0.1399 total. Conservative external only three supported
entries across blocks, +$0.1427, not reliable. The frozen recipe fails to
establish economic generalization. No actual fills, orders or promotion.

```sh
python -m unittest test_king_frozen_micro_context
python king_frozen_micro_context.py --archive-root /private/archive \
  --input-manifest /private/m112_input_manifest.json --input-manifest-sha256 MANIFEST_SHA \
  --features /private/new-features.json --output /private/new-report.json
```
