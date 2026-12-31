# M111: independent microstructure recipe on August eight-minute value markets

Economic objective: test whether the same causal six price/size-flow inputs
improve both-side selection outside the July four-minute experiment, with
a different month and time remaining. Only the earlier-authorized August
1–22 normalized archive is read. Fresh independent source data were accessed
from [AWS Public Blockchain Data](https://registry.opendata.aws/aws-public-blockchain/)
on December 31, 2026, using public market-only projections; no account
identifiers. July 31 warmup included. M106 unique daily BTC mark match,
source/event time cutoff, and M109 fixed models, thresholds, fee/debit cap
and minimum earlier coverage unchanged. Ambiguous August 8–9 source days
are excluded before reviewing target outcomes. This is a distinct calendar
and horizon, not an untouched outcome test (the August labels are reused).

1,890/2,082 historical markets matched; 1,228 evaluated across 14 qualified
close-days. On the modeled direct fee route, the 14-input model had 30
supported entries, 22 wins and +$0.2712 after modeled fees, compared with
-$0.1588 for the common 8-input baseline (3 supported, one win). Without
the largest modeled win the external model remains +$0.1707; removing the
best positive day makes net slightly negative. Conservative fee only one
supported entry earned +$0.08; sparse. Paired MSE uncertainty crosses zero.
No actual fill, independent outcome validation, or reliable live profit.

```sh
python -m unittest test_king_aug_micro_context test_king_micro_context
python king_aug_micro_context.py --archive-root /private/archive \
  --manifest /private/micro_manifest.json --manifest-sha256 MANIFEST_SHA \
  --identity /private/micro_identity.json --identity-sha256 IDENTITY_SHA \
  --features /private/new-features.json --output /private/new-report.json
```
