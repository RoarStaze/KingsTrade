# M212 — restored January warmup and source lineage

Economic objective: test whether previously archived earlier data improves
conditional settlement probability and after-fee value on an earlier
calendar than the previous KingsTrade study. No new data collection,
model recipe, price threshold or live rule.

## Provenance

Inspection of original checked-in KalshiEdge source at the respective
merged commits establishes that the following producers use the same
three helper blobs: `public_btc480_fresh.py` 
`76336008f2f64857abd8dac15404884e4edac6cf`,
`public_btc480_print_support.py`
`6320c8a68e9ae1c616882cc9e3268d02c65b4c9b`, and
`public_btc480_benchmark.py`
`3e0c74c0ce1238c6979a53ab87ee84070216c5f3`.

| Original PR | Producer at exact commit | Git blob |
|---|---|---|
| #504 | [public_btc480_print_support.py](https://github.com/RoarStaze/KalshiEdge/blob/7de279eaf4a92566f27350cba7fe1256d59f39e4/src/kalshi_edge/bootstrap/public_btc480_print_support.py) | `6320c8a68e9ae1c616882cc9e3268d02c65b4c9b` |
| #507 | [public_btc480_joint_support.py](https://github.com/RoarStaze/KalshiEdge/blob/09e7a4b068a395beb2119de2f5f84a60eb2f74f3/src/kalshi_edge/bootstrap/public_btc480_joint_support.py) | `890cbc6a22316bccff1d403044a8b9dc250a0c75` |
| #509 | [public_btc480_frozen_replication.py](https://github.com/RoarStaze/KalshiEdge/blob/3aa9357b72b063cedab6c816ae60ba2bd89cddfb/src/kalshi_edge/bootstrap/public_btc480_frozen_replication.py) | `5890dfdd62aecbd46043af6573a5adb9d9d37930` |
| #511 | [public_btc_horizons.py](https://github.com/RoarStaze/KalshiEdge/blob/613a2a46a27408281e2d6f4f11ff13bf9b64cb6e/src/kalshi_edge/bootstrap/public_btc_horizons.py) | `36643e1c11c1de2825983f40ea3e6c9a1c841c06` |
| #513 | [public_btc480_multiblock.py](https://github.com/RoarStaze/KalshiEdge/blob/e2a49061adea5056deb0b0e931b52183f5e554e9/src/kalshi_edge/bootstrap/public_btc480_multiblock.py) | `ab2bf88f203822befdb6fc45d591d27136ca9921` |
| #515 | [public_btc480_july_replication.py](https://github.com/RoarStaze/KalshiEdge/blob/f832240166df9993b0309d770a45cf837c5ee6ea/src/kalshi_edge/bootstrap/public_btc480_july_replication.py) | `de6a2aee23e76df2340961791cccbf0ab0404a5f` |
| #518 | [public_btc480_tail_calibration.py](https://github.com/RoarStaze/KalshiEdge/blob/18f56362b10e9344df4293e3ae19056158d3fbb8/src/kalshi_edge/bootstrap/public_btc480_tail_calibration.py) | `46a4abcbcb1a95f7528f05e0e8eb59c13a9c2b49` |
| #520 | [public_btc480_sept_replication.py](https://github.com/RoarStaze/KalshiEdge/blob/a0c8f32b440e061e34b44e4e522409844fb0f732/src/kalshi_edge/bootstrap/public_btc480_sept_replication.py) | `53c1bb3b50aaa1165ff8135d357f7a62c717db6c` |
| #524 | [public_btc480_strike_tail.py](https://github.com/RoarStaze/KalshiEdge/blob/bbcff53c89e8fe05bb559744abf195cdd7461844/src/kalshi_edge/bootstrap/public_btc480_strike_tail.py) | `77a455b75a3bf9fd4ca7da4f681d58d3e281d6fc` |
| #526 | [public_btc480_multiscale_flow.py](https://github.com/RoarStaze/KalshiEdge/blob/4dbb90d7b7b0002167ed2db02e93fb967de771c4/src/kalshi_edge/bootstrap/public_btc480_multiscale_flow.py) | `20e5e261e77c422da0b91b9e0219e9bb2ad4c973` |
| #528 | [public_btc480_feb_recipe.py](https://github.com/RoarStaze/KalshiEdge/blob/477808c8f5b0c53bfa4679120d39ebca3fabe4a6/src/kalshi_edge/bootstrap/public_btc480_feb_recipe.py) | `607e00aea97b7f694959b0aeffc7019118bc4b1f` |
| #532 | [public_btc480_side_price.py](https://github.com/RoarStaze/KalshiEdge/blob/bc04a60f787fb277e41754dfa024dbc0d86befac/src/kalshi_edge/bootstrap/public_btc480_side_price.py) | `ee85db385bfc16661fe7775baa9fee9eab1ca3ef` |

All 11 existing print archives and the recovered January archive have
common source semantics: earlier candle quote, fresh predecision trade
price, conservative normalized bid/ask envelope, and post-decision
price-binned same-side quantities. June, July replication, May, September
and April call the same paired producer helper
`36643e1c11c1de2825983f40ea3e6c9a1c841c06`. January and February
share the March flow helper `20e5e261e77c422da0b91b9e0219e9bb2ad4c973`;
the longer predecision flow window is filtered back to fifteen seconds
for the original fresh-price features. November/August use separate
fresh-price and print-window collection. Their frozen/afterwards price
enrichment retains the same three helper blobs.

This is static producer inspection and exact archive digest validation,
not raw feed reconstruction or proof of availability at the observed
clock. All use delayed candle information and trade extrema for the
envelope; the +1 to <+5-second print buckets do not retain actual order
receipts, book depth, queue position or fill information. No source calls
were made.

## New earlier-calendar evaluation

Restore the prior January 14–31, **2026** normalized cache (1388 rounds,
1386 with original eligible options) from its exact previously authorized
source. February: 2541/2538, with 1236 earlier and 1302 later evaluation
rounds before fee-specific resizing. January and February tickers/closes
are disjoint. Jan training uses the existing 30-minute settlement
receipt embargo. Both calendars were previously analyzed in KalshiEdge;
February 1–14 was earlier than M182's evaluation, not a fresh independent
holdout.

Use the same common8 factorized and reverse models (raw market prior or
earlier intercept), fixed ten-cent all-inclusive debit, original support
and fee scenarios. No new model selection. At Feb 1 fit January only.
At Feb 15 compare the exact M182 prior February-only control (replay and
raw/intercept forecast metrics reproduced) with pooled January + February
first half training.

| Fee / model | Feb 1–14, January training | Feb 15–28, Feb training | Feb 15–28, pooled training |
|---|---:|---:|---:|
| Direct factorized | 1/1 +.0701 | 1/0 -.1000 | 0/0 .0000 |
| Direct raw reverse | 0/0 .0000 | 0/0 .0000 | 0/0 .0000 |
| Direct intercept reverse | 0/0 .0000 | 0/0 .0000 | 1/0 -.0965 |
| Cent factorized | 0/0 .0000 | 1/0 -.1000 | 0/0 .0000 |
| Cent raw reverse | 0/0 .0000 | 0/0 .0000 | 0/0 .0000 |
| Cent intercept reverse | 0/0 .0000 | 0/0 .0000 | 0/0 .0000 |

Cells are supported/wins and hypothetical modeled dollars. The expanded
training set has 2620 direct and 2511 cent training rounds (32 dates),
versus 1234 and 1196 using February only (14 dates). Later direct
intercept accuracy remains 73.118%; Brier improves slightly from .173999
to .173672 but raw market Brier .173079 remains better. All six paired
joint-dollar error intervals include zero. The only positive result is
a single hypothetical January-trained direct win in the first half;
the conservative route abstains. No repeatable profit, no actual fills,
no promotion. No-trade remains $0.

Private January archive SHA-256 `74dd465a9882cec34c64f6ee14c1bdc5e9fb17561ef347b5bd2b8a9fa31f6554`.
Report SHA-256 `9c17864e0f86d7c74e5d36207278d4598733c8abe81716d91c997fba87a65e1f`.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_january_warmup.py \
 --jan /private/KalshiEdge_BTC480_Jan_Side_Price_Normalized_20260114_20260131.json \
 --feb /private/KalshiEdge_BTC480_Feb_Recipe_Normalized_20260201_20260228.json \
 --m182-report /private/m182_verified.json --output /private/m212_new.json
```

