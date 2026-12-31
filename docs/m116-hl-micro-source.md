# M116: independent explicit-BTC historical source readiness

Economic objective: qualify a second trade-flow source for value candidate
research after later Lighter research failed to demonstrate robust net
returns. The [AWS Open Data registry](https://registry.opendata.aws/aws-public-blockchain/)
and [provider research article](https://repost.aws/articles/ARGES2ueE6Sh2gaRe3sQI9nA/exploring-hyperliquid-data-analyze-trades-funding-and-liquidations-with-amazon-athena)
describe the public historical analytics archive. It was accessed December
31, 2026 via anonymous HTTPS only (no direct venue API, account, paid
service, or wallet fields). The [venue schema documentation](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket/subscriptions)
defines crossed fills as taker orders.

Projection only: coin, event time, source block time, price, size,
crossed flag, side and trade ID. Explicit BTC plus crossed taker,
integer-scaled price/size, no account/wallet/position/fee/PnL/transaction
hash/order fields. Any liquidations are included because the wallet-bearing
liquidation struct was not read. Block time is a source-clock proxy, not
actual receipt (pilot event and block clocks coincided). Exact source
object ETag and range size verified during collection, SHA-pinned private
normalized projections, deduplicated trade IDs within and between hours.
The offline module only reads those projections; all market records remain
private.

Empirical July 1 plus June 30 hour 23 warmup: 25 source hour projections,
571,140 valid BTC taker trades, no duplicate IDs after validation, all
96 four-minute checkpoint-clock windows have valid causal source features.
The offline source-readiness report reproduces byte-for-byte. No
settlement labels were consulted, no economic claims, actual fills,
orders or promotion. Next test compares this source against the common
and previous external recipe using identical earlier-only historical data.

```sh
python -m unittest test_king_hl_micro_source
python king_hl_micro_source.py --manifest /private/day_manifest.json \
  --manifest-sha256 MANIFEST_SHA --output /private/new-source-report.json
```
