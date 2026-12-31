# M109: compare daily earlier-only independent microstructure

Economic objective: identify both-side price/value discrepancies with fresh
historical trade context, not directional accuracy. Daily UTC expanding earlier
fits use the same M107 matched population, identity/clock checks, and fixed
8 common versus 14 extended inputs (C=.05), M90 ten-cent debit and two fee
scenarios. Both competitors skip a day unless at least 500 earlier markets
and seven earlier settlement-receipt-qualified days are available; require
seven evaluated days and 500 matched markets overall. One continuous ledger
per case; no margin or fee selection, actual orders, or model promotion.

On reused July data the extended model gave modeled +$2.8276 on 62 supports
(30 wins) versus +$0.3316 on 41 (19 wins) for direct fees. After removing
its largest $2.2401 win, +$0.5875 remains; removing any one day still leaves
positive modeled net. The conservative rounded fee scenario gave +$0.42697
on just six supports, versus -$0.19875 on two; removing its biggest win
makes it negative. Paired net prediction error uncertainty includes zero.
This is retrospective research (the source clock is not actual receipt
and source IDs are inferred). The historical outcomes were already observed;
neither live profitability nor a reproducible edge is established.

```sh
python -m unittest test_king_daily_micro_context
python king_daily_micro_context.py --archive-root /private/archive \
  --manifest /private/micro_manifest.json --identity /private/micro_identity.json \
  --features /private/new-features.json --output /private/new-report.json
```
