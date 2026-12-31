# M115: frozen July four-minute model on August eight-minute supports

Economic objective: determine whether the learned acquisition-conditioned
value discrepancy, rather than only the feature recipe, transfers between
calendar and horizon. Fit on 1,597 earlier July matched markets with all
settlement receipts prior to August 1 minus 30 minutes; freeze separate
common and external models under both modeled fee scenarios. Evaluate all
1,890 matched August eight-minute targets, no re-fit, offset, or margin
tuning. Identical price/debit and support proxy, no-trade comparator, one
position through receipt.

On the modeled direct route the external model earned +$0.0894 (139
supported, 83 wins) compared with -$0.6963 for the common model (84
supported, 44 wins). Removing the largest $0.3707 win makes the external
result negative. The conservative route lost $0.0961 for external versus
-$0.10 common. Paired net prediction error uncertainty includes zero.
The previously observed August labels are not a pristine holdout. This
does not establish reliable transfer profitability or authorize trades.

```sh
python -m unittest test_king_micro_horizon_transfer
python king_micro_horizon_transfer.py --archive-root /private/archive \
  --july-manifest /private/july/micro_manifest.json --july-identity /private/july/micro_identity.json \
  --aug-manifest /private/aug/micro_manifest.json --aug-sha256 AUG_SHA \
  --aug-identity /private/aug/micro_identity.json --aug-identity-sha256 ID_SHA \
  --output /private/new-report.json
```
