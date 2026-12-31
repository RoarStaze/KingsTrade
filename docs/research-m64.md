# M64 — Frozen depth-pressure replication

Economic objective: test whether the exploratory M63 value diagnostic survives a chronologically subsequent historical block without altering fit, entry policy or feature definitions. Verify the private frozen report hash and exactly reproduce its previous training/validation/later report on the original private archive before reading any replication book data. Freeze the original path and augmented model coefficient and scaling arrays. The separate Oct 21–31 UTC period is a scoring calendar only and training functions reject it. Require at least 500 matched markets and seven days. Reuse the same validated quote and order book timestamp alignment, fee and reserve assumptions, no-trade control, fixed first qualifying entry, paired Brier comparison, and descriptive positive estimated unit-edge accounting. No new fitting or parameter selection on the replication block.

This is a previously studied historical target archive, not an independent untouched test or actual fills. No trading, production model changes or promotion. Market-source documents and safeguards are those in [M62/M63](research-m62.md). Preserve private raw files, derived manifests, verified report and their exact digests.

```sh
python -m king_depth_replication --rows /private/synchronized_rows.json \
  --quotes /private/horizon_quotes.json --prior-manifest /private/derived-earlier.json \
  --prior-manifest-sha256 EARLIER_MANIFEST_SHA256 \
  --prior-report /private/m63.json --prior-report-sha256 FROZEN_REPORT_SHA256 \
  --manifest /private/derived-replication.json --manifest-sha256 REPLICATION_MANIFEST_SHA256 \
  --output /private/m64.json
```

No raw data, manifest, private results or trained model coefficients belong in the repository.
