# M62 — Timestamp-aligned independent BTC book pressure

Economic objective: determine whether externally observed order-book pressure adds settlement value beyond the lagged binary-contract quote path. Historical BTC L2 snapshot data comes from the [AWS Public Blockchain Data open registry](https://registry.opendata.aws/aws-public-blockchain/) (accessed 2026-12-31), through the Hyperliquid-supplied public research archive. This is offline analysis of the open dataset, not use of a trading service, exchange account, or transaction interface.

The fixed historical blocks are Sep 25–Oct 6, Nov 1–7, and Nov 15–21 UTC, chosen by chronology with one prior hour per block. Compare the lagged quote feature baseline and a four-feature augmented signed offset (top one, five and twenty level size imbalance; previous-minute top-five change). Source event and recorder capture clocks must precede the lagged quote cutoff by two seconds and each selected book must be at most 30 seconds old by source event time. The full sorted uncrossed book is required, missing/stale books exclude the same opportunities from every comparison, and a recorded timestamp is not proof of the user's receipt. No threshold adjustment, forward model refitting, early exit, fills or live trading. The existing fixed first-entry economics and abstention baseline remain unchanged. Report market-weighted paired Brier differences with exploratory UTC-day intervals. Require 500 matched earlier markets, 200 each in the later partitions, and five distinct days each before fitting. This is an exploratory reuse of known settlement outcomes, not an independent target holdout.

The module receives only privately downloaded, authorized raw hourly LZ4 files and a private derived JSON manifest containing the archive-source link, exact block ranges, each expected UTC hour and either a missing/invalid error or file identity, byte size, SHA256, snapshot count, invalid count and the derived five-field tuples (recorder time, source event time, three imbalances). It rederives and verifies every tuple from the corresponding raw compressed file before use. Install `lz4` in the offline research environment. Use existing M56 authorized row/quote inputs and a new external output path:

```sh
python -m king_depth_context --rows /private/synchronized_rows.json \
  --quotes /private/horizon_quotes.json --manifest /private/derived.json \
  --manifest-sha256 MANIFEST_SHA256 --output /private/m62.json
```

Do not commit market data, manifest, report, or weights. No order submission or network collection path is included.

## M63 — Earlier-calendar coverage contingency

When the original later block fails the minimum matched-coverage gate before fitting, the separate fixed earlier-calendar analysis retains Sep 25–Oct 6 training and uses Oct 7–13 validation and Oct 14–20 later. These immediately succeeding dates are chosen by coverage/chronology only, not model outcomes. The partition boundaries move to Oct 7 and Oct 14 with the same 15-minute settlement embargo. The feature cutoff, regularization, coverage requirements, scenario economics and no-trade control remain unchanged. No model fits on an insufficient cohort. Supply the corresponding independently acquired private earlier-block manifest (duplicate boundary hours listed once) and the explicit flag `--earlier-coverage-study`; the default original M62 calendar remains unchanged.

For the earlier-calendar study, a separate descriptive first strictly positive estimated unit edge report uses the fixed ten-contract fee calculation and one-cent reserve. It is not an alternative entry policy or lower trading gate. Count missing quote support separately and compare all, indicative best-candle and indicative worst-candle subsets without retrying or selecting thresholds.
