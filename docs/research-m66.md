# M66 — Paired 480/240-second fresh-print depth comparison

Economic objective: determine whether two eligible prediction checkpoints let the original King research rules identify a credible earlier or later price-value discrepancy. Use the exact previously studied July 1–20 paired target/print archive and the separate BTC L2 open-data archive from [AWS Public Blockchain Data](https://registry.opendata.aws/aws-public-blockchain/), as documented in M62/M65. The same pre-trade cutoff (checkpoint minus 17 seconds), source-event age, and valid depth criteria apply to both horizons. Retain a market only if both checkpoints have depth context and consistent settlement identity. Use a pooled symmetric print baseline plus signed horizon interaction, and fixed four depth-pressure features; each market receives equal total training weight across its paired observations.

Fit July 1–10, compare July 11–14 and July 15–20 with the 30-minute boundary settlement embargo and no later fitting. Require 500/200/400 matched paired markets and five/four/five days respectively; if insufficient, return coverage and do not fit. The benchmark compares the unchanged M54 paper candidate at either checkpoint and first genuine qualifying checkpoint, with one proposal, later same-side print-volume evidence, and no-trade control. Report forecast and positive-unit-edge diagnostics separately for each horizon. This is a fixed exploratory reuse of historical outcomes, not independent holdout evidence, executable prices or actual fills. No live changes, orders or promotion.

```sh
python -m king_paired_depth --archive /private/july-paired.json \
  --manifest /private/derived-july-paired.json --manifest-sha256 MANIFEST_SHA256 \
  --output /private/m66.json
```

The manifest contains hourly source files from July 1–20 and one prior hour only. Use the verified private inputs; no raw source records, private report or model weights belong in the repository.
