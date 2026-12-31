# M61 — Independent perpetual-market leverage context

Economic objective: determine whether a new source of price dislocation and open-interest information adds settlement-value information beyond the contract quote path. Use historical BTC asset contexts provided through [AWS Public Blockchain Data](https://registry.opendata.aws/aws-public-blockchain/) (accessed 2026-12-31), supplied by Hyperliquid for open-data analytics. No exchange account, trading interface, credentials, paid AWS resources, wallet-level data or API order path is used. The module is offline and accepts only locally provided research-authorized inputs. Recheck source terms before acquisition; never publish raw files, private reports or model weights.

Three fixed signed features: log perpetual midpoint/oracle ratio, five-minute change in that ratio, and signed log five-minute open-interest change (direction of the midpoint return). Require exact timestamp alignment, two-minute lag and uninterrupted prior six minute observations. The lag is an assumed availability buffer rather than measured receipt. Invalid or missing contexts exclude the same checkpoints from every comparison, never substitute zeros. The existing M56 chronological splits, fixed regularizer, both-side evaluation, first qualifying entry, fee/reserve assumptions and no-trade control remain unchanged. Compare raw market, matched quote path, and the augmented path, fitting only earlier training examples. Require at least 500 matched training markets, 200 in each later partition and ten days per partition. Sparse source coverage can materially bias the cohort. No independent new outcome holdout, actual fill, trading signal promotion or profitability claim.

To reproduce, install PyArrow in the research environment and use the same authorized historical rows and quote inputs as M56. Provide a private JSON manifest of date-ordered daily source files (2026-09-24 through 2026-12-02), with source registry URL and each date's file name, byte size, SHA256 and filtered BTC row count, or an explicit error for missing or invalid days. Pass the manifest's SHA256 and a new private output path:

```sh
python -m king_leverage_context --rows /private/synchronized_rows.json \
  --quotes /private/horizon_quotes.json --manifest /private/manifest.json \
  --manifest-sha256 MANIFEST_SHA256 --output /private/m61.json
```
