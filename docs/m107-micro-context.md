# M107: independent historical trade flow and price dynamics

Economic objective: compare evidence for a price/value discrepancy on either
contract side, including acquisition support and settlement payout, against
the same market-only/structural baseline and abstention. This does not claim to
replicate the King's undisclosed signal or predict actual fills.

The offline input is a private normalized projection of the AWS Open Data
[analytics archive](https://registry.opendata.aws/aws-public-blockchain/) (see
M106). Only public market ID, event and transaction clocks, price, size, maker
ask flag, trade type and trade ID were projected; no account identifiers. Each
day's projected object must match the independently audited source object
identity (size and ETag), have a unique candidate matching the explicit BTC
marks with the M106 tolerance, and pass the immutable SHA-256/time/price/size
checks. Ambiguous days are excluded, irrespective of returns. The normalization
retains only ordinary trades with valid positive price/size and source clock
0–30 seconds after event time. The source clock is not actual receipt time.
The inferred series is not an authoritative exchange product mapping.
Full-day identity checks are retrospective source quality checks, not a live
availability guarantee.

At the fixed 240-second research decision, all external events **and** transaction
clocks must precede decision minus 17 seconds. Extract side-signed log-return
and size imbalance over 5, 30 and 60 seconds; the current and earlier as-of
prices must be no more than 10 seconds old. Missing windows exclude both
models' matching row. Use earlier-only fixed C=.05 joint logistic models over
8 common inputs versus the same 8 plus the six new features, fixed original
and alternate calendars, and the previous earlier-only correction. Require
at least 500 markets across seven training days, 200 across four for
calibration or each target. Same M90 all-inclusive $0.10 modeled fee/debit
cap, both-side margin, one outstanding position, hold through settlement.
No assumed trade equals actual execution; the July settlement outcomes were
already used in earlier exploratory research, so this is not an untouched test.

Offline reproduction, with the private archive and immutable manifests:

```sh
python -m unittest test_king_micro_context
python king_micro_context.py --archive-root /private/archive \
  --manifest /private/micro_manifest.json --manifest-sha256 MANIFEST_SHA \
  --identity /private/micro_identity.json --identity-sha256 IDENTITY_SHA \
  --output /private/new-report.json
```

No model promotion, actual orders or source download is performed by the CLI.

Historical result: three ambiguous source days were excluded (July 4, 5 and 12).
1,597 of 1,888 paired markets retained. Original calendar failed the minimum
training-day requirement. On the qualified alternate calendar, the extended
corrected model returned -$0.0847 and +$2.1730 versus common-input corrected
+$0.0020 and +$2.8225 in the two blocks. No improvement established. Both
blocks reuse July outcomes and are not independent profitability evidence.
