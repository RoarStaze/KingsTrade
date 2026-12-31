# M209 — Unique historical evidence census

Economic objective: distinguish evidence for executable entry cost from repeated
model trials on the same settlement labels. No new model, threshold, order,
promotion, fee assumption or bankroll rule is introduced. No-trade remains
the economic comparator ($0 modeled P&L); this audit estimates no P&L.

The 11 exact normalized print archives and exact October/November Futures
forecast archive are read-only private inputs. The census checks pinned hashes,
original calendar, normalized row/receipt validity, ticker and close uniqueness,
and paired checkpoint identity. No individual market, print, price, feature,
or outcome is exported. The UTC 15-minute grid is a theoretical coverage
denominator, not proof that a contract was actually listed in every slot.

| Evidence | Unique markets | Days with records |
|---|---:|---:|
| 480-second price-binned print proxy | 20,973 | 224 |
| Both checkpoints with eligible sides | 1,888 | July 1–20 only |
| Additional Futures forecast-only | 5,120 | Oct 1–28, Nov 2–27 |
| Forecast union | 26,093 | 278 |

There is no ticker or close overlap between the 11 print sources and the
Futures source. The four-minute sample is a subset, not 1,892 additional
independent outcomes. Of 20,973 early markets, 20,016 have both eligible
side options, 952 one, and 5 none. Late: 1,616 both, 272 one, 4 none.
The full February 1–December 2 UTC grid has 29,280 theoretical slots.
Print coverage is 20,973/29,280 (71.63%); forecast union 26,093/29,280
(89.12%). Print archives leave 81 days with no rows (longest run 58);
the forecast union leaves 27 (longest run 23).

## Acquisition evidence limits

| Side-level evidence (not a trade policy) | 480 sec | 240 sec |
|---|---:|---:|
| Eligible sides | 40,984 | 3,504 |
| Any subsequent same-side print | 40,257 | 3,500 |
| Aggregate quantity >= 0.1 at modeled price or lower | 37,337 | 3,296 |
| Aggregate quantity >= 1 | 37,321 | 3,295 |
| Aggregate quantity >= 10 | 35,807 | 3,288 |

Modeled price is the existing original last-side price plus one cent,
subject to original option eligibility. This is a descriptive count across
all sides, not selected opportunities, and does not establish executable
ask, queue priority, latency, receipt timestamps, fee route, or fill.
Print quantities at a price cannot establish that our own hypothetical
order would have filled. The 5,120 Futures records add forecast outcomes,
not print support. These normalized inputs contain no realized account
fills or executable book/receipt evidence.

M206 showed that every tested dual-fee-positive variant relied on the same
July subset and lost its positive result under best-day removal. M209
demonstrates why recutting that July sample is not independent replication.
The broad early archive has substantial prior coverage, but it too has
already been examined. Do not treat unused combinations of its labels as
an untouched holdout, assign acquisition support to the Futures archive,
or fit additional price/clock settings simply to search for a positive
historical result. Further offline work should require a genuinely distinct
predecision signal, a measurement improvement, or a fixed independent
falsification question; preserve the frozen prospective protocols and
do not claim profitability from these inputs.

## Reproduction

Run from the repository root using the earlier authorized private normalized
files; do not download or export market data from this script.

```sh
python king_archive_census.py --archive-root /private/normalized \
  --futures /private/KalshiEdge_BTC480_Futures_Normalized_20261001_20261127.json \
  --output /private/new-census.json
```
