# M119: explicitBTC trade-flow comparison for economic value

Economic objective: identify side-specific price/value discrepancy
rather than maximize directional accuracy. M118's prior source did not
generalize economically; compare an independent explicit-BTC source from
the same licensed public AWS archive initiative. The [AWS registry](https://registry.opendata.aws/aws-public-blockchain/)
lists the independent Hyperliquid dataset. It was accessed on December
31, 2026 through anonymous HTTPS range requests to the public analytics
archive, not a direct exchange API or account. The official venue
documentation defines crossed trades as taker fills; only projected
market fields and trade IDs were used. No account fields, wallet
identity, individual P&L or order records were read or published.

The M116 explicit symbol, clock and immutable source-projection rules
apply. Source clock is block time, not verified user receipt. Input
features are fixed 5/30/60-second causal log returns and taker size
imbalances using the same 17-second availability guard as M107. Missing
hours/invalid or duplicate source data are excluded, not imputed.
The archived feature grids and coverage reports are hash-verified for
all fixed July 1–20 calendar dates before reading existing authorized
market outcome material. Nothing was collected from Kalshi directly.

The comparison retains identical markets present in both independent
sources, fits the same common8, Lighter14, and Hyperliquid14 models only
using earlier daily settlement-receipt-eligible training, fixed C=.05,
both historical fee scenarios, $0.10 debit ceiling, and fixed value
margins. No-trade is the baseline, one position remains outstanding to
settlement receipt; supports are public-print proxies, not actual fills.
Previously observed July outcomes are reused, not an independent holdout.
No order or model authorization.

```sh
python -m unittest test_king_explicit_micro_compare
python king_explicit_micro_compare.py --archive-root /private/archive \
  --source-grid-manifest /private/m119_input_manifest.json \
  --source-grid-manifest-sha256 MANIFEST_SHA \
  --lighter-features /private/m109_features.json --output /private/new-report.json
```

## Observed historical result

20 fixed calendar days, 497 of 500 hour projections including overlapping
warmup (three HTTP 503 source hours excluded), 1,886/1,920 explicit source
feature windows. Explicit coverage 1,854/1,888 candidate markets, Lighter
1,597, common matched 1,573; 932 evaluated markets across 11 qualified
close days. Modeled direct fee: common +$0.7620 (30/16 supported/wins),
Lighter +$3.1634 (55/28), explicit −$0.3990 (41/18). Conservative common
−$0.0991, Lighter +$0.52745 (5/2, negative sans largest), explicit −$0.39585
(4/0). Explicit new source alone did not improve modeled value. Lighter
already failed later-date validation; this overlapping reused subset
does not restore live qualification.
