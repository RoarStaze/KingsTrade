# M58 — First-trigger signal attribution

Economic objective: diagnose whether a previously selected price-value discrepancy represents plausible settlement value or transient quote movement. This is not a new strategy. Given authorized local copies of the original first-trigger research report, synchronized market rows, and historical quote candles, the audit checks market identity, settlement timing, original quote, outcome, and fixed-quantity fee accounting before comparing the selected side's midpoint one minute before, at, and one minute after the original observation. It reports forecast error, market residual, paired Brier difference, midpoint repricing, and original hypothetical settlement economics against abstention. It keeps every original partition distinct, counts missing adjacent quotes instead of making them zero, and uses day-block exploratory intervals only with at least five days.

Midpoint repricing is not a realizable sale price or fill; subsequent candles are diagnostics only, not entry features. No model is fitted, no thresholds are tuned, no early-exit policy is introduced, and there is no claim of independent test evidence. Restrict processing to lawfully authorized private pre-protection archives. The tool has no network/credential/order path and writes its report outside the checkout. Do not commit private inputs, reports, or artifacts.

Example (the caller supplies the exact local file hashes):

```sh
python -m king_signal_attribution \
  --rows /private/synchronized_rows.json --rows-sha256 ROWS_SHA256 \
  --quotes /private/horizon_quotes.json --quotes-sha256 QUOTES_SHA256 \
  --original /private/king_late_report.json --original-sha256 REPORT_SHA256 \
  --output /private/attribution.json
```
