# M156–M159: unit market-prior settlement diagnostics

These are research-only experiments on existing previously examined historical
settlement and indicative print-support archives, not actual fills, independent
profitability evidence, or changes to live execution. No protected outcomes or
external source collection; fees are alternative modeled scenarios.

## M156: daily earlier-only anchoring

One canonical YES label per market, with market logit exactly fixed as
offset. Fit a standardized residual and intercept by NLL + 30 ||b||².
The shared support-if-win/loss models yield coherent acquisition-conditioned
settlement estimates. Original M149 factorized controls reproduced exactly.
Use identical $0.10 modeled debit cap, risk, hold and both fee routes.

| Cohort / fee | Raw forecast accuracy | Common anchor accuracy | Raw reversal net | Anchor net | Dispersion-factorized net |
|---|---:|---:|---:|---:|---:|
| July / conservative whole-cent | 86.36% | 86.36% | -$0.0953 | -$0.0999 | -$0.5417 |
| July / direct modeled | 86.36% | 86.36% | -$0.1401 | +$0.0909 | -$1.9102 |
| August / conservative whole-cent | 75.93% | 75.34% | -$0.0961 | -$0.0658 | -$0.2118 |
| August / direct modeled | 75.93% | 75.34% | -$0.0565 | +$0.6051 | +$0.6283 |

July anchor direct modeled net is negative excluding the largest win.
August anchor direct modeled 17 supported / 13 wins, net +$0.4517
without largest win, +$0.4016 worst leave-day result. Conservative
fee model loses and raw market forecast accuracy is better.

Private M156 report SHA256
`47a547e52b7bd3b4cfe672322a12256082a03326565c7c17ea6b38aaefc07665`.

## M157: freeze July fit, stress August

No August adjustment: fit on 1,560 prior matched July rows with the
30-minute receipt embargo and score 1,838 August rows. Reproduce M151
matched base and explicit dispersion controls exactly. Raw quote accuracy
77.20%, Brier .159941; common anchor 76.50%, Brier .161218.

| Fee | Factorized base | Raw reverse | Common anchor | Common dispersion anchor | Explicit dispersion anchor |
|---|---:|---:|---:|---:|---:|
| Conservative whole-cent | $0 | $0 | -$0.0908 | -$0.0908 | -$0.2882 |
| Direct modeled | +$0.4511 | -$0.0646 | -$0.6515 | -$0.6515 | -$1.0414 |

Frozen transfer fails. No promotion. Private M157 report SHA256
`73dd16223529e6c6b7a67ea65938fa9c15368a1738c22b73e55741b6f2d56ba2`.

## M158: larger monthly expanding chronology

Exactly reproduce M138 nine blocks across eleven signed existing archives.
Direct case 18,430 scored markets; conservative case 18,402 markets with
feasible options, each one counted once. No change in underlying economic
gate, entry, assumed debit, settlement holding, or modeled risk.

| Fee / model | Accuracy | Brier | Supported / wins | Modeled net |
|---|---:|---:|---:|---:|
| Direct / factorized | — | — | 77/41 | -$0.5701 |
| Direct / raw quote | 76.432% | .160275 | 45/17 | -$1.0700 |
| Direct / price-only | 76.419% | .160306 | 51/20 | -$1.0710 |
| Direct / full reverse | 76.337% | .160848 | 382/189 | -$2.2907 |
| Direct / unit offset | 76.457% | .160226 | 71/32 | -$1.3085 |
| Conservative / factorized | — | — | 7/1 | -$0.5352 |
| Conservative / raw quote | 76.397% | .160512 | 11/1 | -$0.8755 |
| Conservative / price-only | 76.388% | .160540 | 12/1 | -$0.97226 |
| Conservative / full reverse | 76.312% | .161067 | 98/34 | -$3.0747 |
| Conservative / unit offset | 76.378% | .160466 | 10/1 | -$0.8420 |

A tiny accuracy/Brier gain in the direct modeled route did not translate
into an economic edge. Both fee routes lose. Accuracy is half-credit
for exact 0.5 forecasts, canonical YES orientation.

Private M158 report SHA256
`40dcf783672aacc044e4d9895d44fab1308c6d4c5335cc1bdbba7172a38cfec4`.

## M159: coin-flip forecast diagnostic

Exact M158 canonical scores reproduced by fixed raw market-confidence
bands; no changes to trading policy. Confidence intervals resample UTC
days (2,000 fixed seed 159), not independent individual rounds. Reused
historical outcomes, not a prospective sample.

| Raw probability distance from 0.5 | Direct count | Raw accuracy | Anchor accuracy |
|---|---:|---:|---:|
| <= .05 (near coinflip) | 1,659 | 54.159% | 54.671% |
| .05–.15 | 3,466 | 59.550% | 59.435% |
| .15–.30 | 5,626 | 74.333% | 74.333% |
| > .30 | 7,679 | 90.402% | 90.402% |

Near coinflip direct difference +0.512 percentage points (95% descriptive
day-cluster interval -1.705 to +2.663 pp); Brier difference +.000781
(worse; interval -.000712 to +.002393). Conservative near-coinflip
difference +0.151 pp (interval -2.037 to +2.359 pp), also worse Brier.
No demonstrated improvement in coinflip forecast skill, and no basis
for using it to select positions.

Private M159 report SHA256
`c5ae8122d134c2fde38139156fe4b4fed001f5457c1216399b3c3a007f7d6111`.
