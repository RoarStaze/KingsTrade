# M192–M193: first economic opportunity with late weighted settlement model

King's disclosed approach seeks positive fee-inclusive value and normally
holds to settlement, rather than requiring a trade at a particular clock.
This is historical research only. Use the exact M108 two-checkpoint
first-qualifying-intent policy: once an intent qualifies at 480s or 240s,
there is no later retry even if the first intent has no historical print
support. The simulated bankroll, receipt lock, $0.10 all-inclusive debit,
modeled fees, and thresholds are unchanged.

M192 keeps the M108 daily 480s model untouched, and substitutes the already
specified M189 conditional settlement weight variants only at 240s. All
original first/early/late M108 records and M189 late-only records reproduce
exactly before mixed replay. The original 1,226 July 8–20 matched markets
are reused, not an independent test.

## M192: daily earlier-only fits

| Fee | Late model | First supported / wins | First net | Late-only net |
|---|---|---:|---:|---:|
| direct centicent | original | 55 / 35 | +$1.5079 | +$1.2097 |
| direct centicent | quantity | 19 / 13 | +$1.2053 | +$0.8783 |
| direct centicent | quantity squared | 9 / 8 | +$0.3270 | $0 |
| cent | original | 4 / 2 | -$0.0687 | -$0.1232 |
| cent | quantity | 5 / 3 | +$0.97945 | +$0.92495 |
| cent | quantity squared | 1 / 1 | +$0.0545 | $0 |

Quantity-weighted late fits with the original eight-minute model reduce
direct modeled drawdown from $0.5074 to $0.1641, but direct total net is
lower. Direct net without largest win +$0.4147, without best day +$0.0402.
Cent net without largest win +$0.2287, without best day -$0.0446. Only five
supported cent entries; the improvement is highly uncertain. No claim of
actual fill, realized profit, or independently validated strategy.

M192 report SHA-256
`c2afe97eb96df16640d71fc0abd59b959d819bf9a5f700102ad6de2eb950fdcb`.

## M193: freeze at earlier calendar blocks

Use the previously defined M191/M77 July 8, 12, and 16 block geometry on
both horizons. The exact M191 late-only baseline and each weighted variant
reproduce; the first-intent policy remains identical. No new fitting
choices or threshold changes.

| Fee | Late model | First supported / wins | First net | Late-only net |
|---|---|---:|---:|---:|
| direct centicent | original | 65 / 35 | -$0.3618 | -$0.0378 |
| direct centicent | quantity | 23 / 13 | +$0.8116 | +$1.0712 |
| direct centicent | quantity squared | 15 / 8 | -$0.2596 | $0 |
| cent | original | 3 / 1 | -$0.1238 | -$0.1238 |
| cent | quantity | 1 / 0 | -$0.0991 | -$0.0991 |
| cent | quantity squared | 0 / 0 | $0 | $0 |

Quantity-weighted direct first intent has +$0.021 net after removing its
largest win; after removing the best day it loses $0.4677. The modeled cent
gain from the daily calendar does not survive this fixed calendar. Both
calendars use overlapping history. This is **not** a robust economic edge,
even though the direct quantity model was positive on both versions.
No model promotion, no rule change, no orders.

Reproduce using original private July archive and prior exact reports:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_mixed_checkpoint_weight.py \
 --archive-root /private/archive --m108-report /private/m108_verified.json \
 --m189-report /private/m189_verified.json --output /private/m192_new.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_frozen_checkpoint_weight.py \
 --archive-root /private/archive --prior-report /private/m191_verified.json \
 --output /private/m193_new.json
```

M193 report SHA-256
`63b4e223c4b37541771e1b21e3a7e367308327f19fd5e9403deeaf669f283d6d`.
