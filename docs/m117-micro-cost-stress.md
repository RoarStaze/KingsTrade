# M117: additional execution-friction sensitivity of historical value tapes

Economic objective: determine whether positive after-modeled-fee results
with a ten-cent entry cap can survive omitted spread/slippage-like costs.
Reproduce M109 July four-minute and M111 August eight-minute exact model
and historical support tapes, including original common comparators. Apply
fixed incremental 0, 1, 3, 5 cents per supported contract without altering
earlier forecasts, support, selection, or settlement. This is a stress
scenario, not actual execution or permission to exceed the original budget.
It holds support fixed, so it does not model adverse changes in fill rates.

On direct-fee external tapes, July +$2.8276 drops to +$2.5438, +$1.9762,
+$1.4086; August +$0.2712 drops to +$0.2232, +$0.1272, +$0.0312.
Break-even extra friction is approximately 9.96 cents/contract and 5.65
cents/contract respectively. However, at 5c both become negative after
removing the largest win, and both exhibit negative day-removal outcomes.
Conservative fee cases remain sparse, and common comparators are weaker.
No actual fills, independent holdout, or demonstrated live profitability.

```sh
python -m unittest test_king_micro_cost_stress
python king_micro_cost_stress.py --archive-root /private/archive \
  --july-manifest /private/july/micro_manifest.json --july-identity /private/july/micro_identity.json \
  --july-report /private/m109_verified.json --aug-manifest /private/aug/micro_manifest.json \
  --aug-sha256 AUG_SHA --aug-identity /private/aug/micro_identity.json \
  --aug-identity-sha256 ID_SHA --aug-report /private/m111_verified.json \
  --output /private/new-report.json
```
