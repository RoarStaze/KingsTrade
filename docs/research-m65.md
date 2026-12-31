# M65 — Fresh-print-aligned independent BTC depth

Economic objective: determine whether independent historical BTC order-book pressure adds value beyond the contract's recent trade prices, using the fixed 480-second checkpoint and existing King paper rules. This differs from the lagged minute-candle research: the normalized market probability is the final five-second pre-checkpoint trade VWAP and the independent source event and recorder times must be strictly earlier than checkpoint minus 17 seconds (before the whole 15-second source-print feature window). Require a complete valid top-20 book and an event age no greater than 30 seconds. All comparisons use the same matched observations.

The fixed signed print-only offset features are logit(VWAP), fresh-minus-stale midpoint, signed 15-second taker imbalance and signed first-to-last price movement. The challenger adds top1/5/20 external book imbalance and preceding-minute top-five change, with the original symmetric offset regularization. Fit only Aug 1–12; compare Aug 13–18 validation, Aug 19–22 later and Aug 23–30 unchanged replication, with a 30-minute settlement embargo at each boundary. Require at least 500/200/200/500 matched markets and five/five/four/seven days. Do not use subsequent prints for either model or the entry decision. Compare raw VWAP, anchored baseline, challenger and abstention using the original fixed M54 paper sizing/5pp margin and ensuing same-side public-print volume screen. A separate first-positive-unit-edge diagnostic uses fixed ten-contract rounded fees and a one-cent reserve, not a lower trading gate. Public trade prices and later volumes are only historical proxies, not executable quotes or fills.

Use the same historical BTC L2 source open AWS registry described in [M62](research-m62.md), with a separate private Aug 1–30 manifest (one prior hour), plus existing authorized normalized August 1–22 and August 23–30 archives. No new outcome holdout, model promotion or order path. Run offline with `lz4` installed:

```sh
python -m king_fresh_depth --first /private/aug1-22.json --later /private/aug23-30.json \
  --manifest /private/derived-august.json --manifest-sha256 MANIFEST_SHA256 \
  --output /private/m65.json
```

Keep all raw inputs, source manifests and report/model outputs private.
