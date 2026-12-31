# M170–M177: calibration attribution and historical economics

Reused existing historical labels only. No external collection, protected
outcomes, model promotion, real orders, or actual fills. Oct/Nov forecast
archive lacks size-specific print support; only explicitly assumed fills
are used in a separate stress, never treated as realized profit.

## M170–M171: identify the source of the extra forecast accuracy

Exact M169 weekly matched additional historical archive across 3,320
rounds. M170 fixed one completed-minute futures taker imbalance feature;
USD+flow and flow-only each matched USD-only anchor accuracy, 74.578%
versus raw market 74.217%. Brier .168553 flow, .168584 USD+flow, .168568
USD-only, and .168922 raw. The added flow did not show stable extra skill.
M170 report SHA256
`e4c2423ffb5a5f82f4acc028f776a4a9f7dd211a618970c69da7ca582cb23810`.

M171 intercept-only earlier base-rate adjustment achieves exactly the
same aggregate accuracy, 74.578%, and near-coinflip score, 53.799% on
329 cases. Intercept-only Brier .168545, slightly better than USD and
flow anchors, paired differences vs those anchors include zero.
This argues against attributing the anchor gain to independent source
features; the simple calibration explains it. No economic claim.
M171 SHA256
`2b1747d8df69e92ebbe9ac2b4dd3f0ab5a23c1fba77dd0e604565c8c0ea2f954`.

## M172: broader intercept-only attribution

Exact M158/M166 monthly controls, same support heads and stake/hold.

| Modeled direct fee (18,430 markets) | Accuracy | Supported/wins | Net |
|---|---:|---:|---:|
| Raw | 76.432% | 45/17 | -$1.0700 |
| Intercept | 76.424% | 47/18 | -$0.9730 |
| Common anchor | 76.457% | 71/32 | -$1.3085 |
| Quote motion | 76.473% | 56/21 | -$1.3000 |

Conservative intercept −$0.9725 vs raw −$0.8755. No robust improvement.
M172 SHA256
`8991a2014eb94e664f6f5aeb55a89d6c21ce9d84b61a1857a300d13c0939e984`.

## M173: deliberately optimistic quote-cost stress

Exact M171 forecasts, archived bid/ask and +1c adverse cost, both modeled
fee scenarios, first qualifying hypothetical intention held to settlement.
An assumption of full acquisition is only a stress, never a real or
supported fill. All four models have **zero qualifying intentions**
in all four fee/cost cases with the original .05 edge policy and $0.10
debit cap. No profit, no policy change. SHA256
`abfdda63dd8b2e45b5850ff21113715bba94df68de6d86652827ac253e259bd3`.

## M174: fixed edge-band diagnostic, not a lowered trading threshold

Exact broad M172 raw and intercept predictions; one max-joint-value side
per market independent of chronological trading/hold; predeclared bins.
The sums below are modeled size-specific support-proxy payoffs, not an
execution ledger or new strategy.

| Fee / model | 0–1c positive edge | 1–3c | 3–5c | >5c |
|---|---:|---:|---:|---:|
| Conservative raw | -$4.17064 | +$1.00261 | -$0.13936 | -$0.8755 |
| Conservative intercept | -$5.05377 | +$0.11699 | +$0.41094 | -$0.9725 |
| Direct raw | -$7.8137 | -$1.4911 | -$0.3799 | -$1.0700 |
| Direct intercept | -$6.8180 | -$2.5165 | +$0.2115 | -$0.9730 |

Every positive bin has day-cluster interval spanning zero; highest
confidence direct and conservative bins negative. No basis to lower the
existing margin to force activity. SHA256
`f4a49dc55109bfadad67fe119ded5d5bd32f58bc0bb1b0e7438890ccfad885ff`.

## M175: USD/USDT archive with actual historical print-support proxies

Four existing normalized USD archives (April, August two pieces,
November), 6,125 source rows; share exact common outcome-conditional
support heads. Earlier fixed chronology and same fee/debit/hold guards.

| Direct modeled | Accuracy | Supported/wins | Net |
|---|---:|---:|---:|
| Factorized base | — | 470/247 | -$4.6598 |
| Raw quote | 76.097% | 26/13 | -$0.0047 |
| Intercept | 76.118% | 25/12 | -$0.1365 |
| USDT gap anchor | 75.827% | 155/89 | -$0.5019 |
| USD gap anchor | 76.097% | 32/15 | -$0.3560 |

Standalone USD direction 75.556% vs USDT 66.840% (not entry models).
Conservative USD anchor 9/2 −$0.5003 vs raw 8/2 −$0.4039.
Better standalone reference does not imply excess value above market.
SHA256 `3dfdb92a829622685f577c008609954b0536a0b79ceaee7f61e4491ec9e660ca`.

## M176: four fixed UTC decision-session base-rate deviations

Original raw and intercept controls reproduced on Oct/Nov 3,320
forecast-only and broad 18,430 direct modeled markets. Oct/Nov session
74.277% vs global 74.578% and raw74.217%; broad direct session 76.413%,
intercept76.424%, raw76.432%. Direct session63/25 −$1.1337, global47/18
−$0.9730, raw45/17 −$1.0700; conservative session10/2 −$0.6078 but still
negative and inconsistent. No skill or profit proof.
SHA256 `4b6a684c65a894df5b517344090babfb296a0950a47aa9f626ab487c3b04649a`.

## M177: isolate USD minus market-implied Gaussian gap disagreement

Same M175 earlier data, exact raw/intercept/USD anchor control.
Direct USD residual42/20 −$0.3745, USDT residual24/12 −$0.0360,
raw26/13 −$0.0047; USD residual direction76.056% vs raw76.097%.
Conservative USD residual16/6 −$0.465 vs raw−$0.4039.
No repeatable edge. SHA256
`d234ab4a7c38612b7df593a6a7a67812a4a667e054e48b187d6d28ec5e386314`.
