# M187: impossible hindsight bottleneck diagnostic

This is **not a strategy, prediction, backtested live candidate, actual fill
or attainable return**. This deliberately impossible scoring-only diagnostic
uses previously seen historical settlement labels and print-support flags to
attribute the source of the value-selection bottleneck. Never expose it to
the live decision path. No source collection, no protected or future labels,
no orders or promotion.

Use the exact M185 Feb/March evaluation population and both fee routes,
earlier-only training for the original support heads, the original $0.10
debit and the unchanged M90 economic replay. Check that the normal market
forecast plus modeled outcome-specific support reproduces the M185 raw tape.

* Support-only hindsight: reveal the historic public-print support proxy
  while leaving the original conditional settlement probability unchanged.
* Settlement-only hindsight: reveal the historical outcome while keeping the
  previously fitted outcome-dependent support probabilities.
* Both: reveal both labels. These are not available before a decision.
* Relaxed ceiling: sum the highest positive supported winning side's
  fee-inclusive payout per market, disregarding the threshold and overlapping
  positions. An impossible upper bound over the specified historical
  print-supported options, not actual executable capacity or realized gains.

| Fee | Raw | Perfect print-support knowledge only | Perfect settlement knowledge only | Both |
|---|---:|---:|---:|---:|
| direct centicent | 2 / 0, -$0.1924 | 4 / 0, -$0.3861 | 2,905 / 2,905, +$263.7571 | 2,976 / 2,976, +$263.9434 |
| cent | 1 / 0, -$0.0982 | 1 / 0, -$0.0982 | 2,261 / 2,261, +$229.43221 | 2,367 / 2,367, +$230.00921 |

Entries are supported / wins and hypothetical net. Only the raw entry
represents ordinary offline forecast replay; the other columns cheat by design
to isolate a factor, and are **not predictive performance numbers**.

Direct and cent relaxed ceilings: 3,382 and 2,674 historical markets had a
positive modeled winning supported option; total impossible relaxed net
$272.0058 and $232.74401, respectively. These are upper bounds for this proxy
population only and are not realistic profit estimates.

Even *knowing the print-support proxy perfectly* did not make the market
forecast's entry policy profitable. This is evidence that improved sizing or
support prediction alone is not the main bottleneck here. Credible conditional
settlement value is the unmet problem; this does not identify the King's
private signal and does not prove any candidate can capture the gap. The
no-trade $0 reference still outperforms the non-hindsight replay.

Run offline with private earlier archives and M182/M185 reports:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_hindsight_diagnostic.py \
 --archive-root /private/archive --m182-report /private/m182_verified.json \
 --m185-report /private/m185_verified.json --output /private/m187_new.json
python -m unittest test_king_hindsight_diagnostic -v
```

Verified report SHA-256:
`537eed0fe823d572a4808f56049898d7f92f893be5365f2c5fa4d25fa8027fbf`.
