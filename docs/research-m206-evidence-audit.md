# M206 — economic evidence audit, December 31

The goal is repeatable after-fee hold-to-settlement economics, not more
experiments on the same observations or a high directional win rate.
This audit reads 31 exact SHA-checked private reports (M104, M108,
M137–138, M178–183, M185–205). The table counts **new model/cohort
appearances**, not statistically independent trials. Repeated controls
are omitted; one-fee-only M104, diagnostic-only M179/M180, impossible
hindsight M187, and forecast-only M204 are not counted as two-fee policy
candidates. M108 timing controls are counted for comparison. New
mixed first-intent variants include an outcome identical to M108 480s
when the late component abstains; they are not two independent successes.

All replay results are historical print-supported proxies with a
modeled debit and fee scenario, not actual fills or realized P&L.
No model is selected or promoted by the audit.

## 66 model/cohort appearances, five overlapping date sets

| Family | Appearances | Direct positive | Conservative positive | Both positive |
|---|---:|---:|---:|---:|
| Timing / first opportunity | 7 | 6 | 3 | 3 |
| Economic training weights | 9 | 2 | 1 | 1 |
| Regime experts | 16 | 2 | 6 | 1 |
| Price calibration / reverse factorization | 21 | 2 | 0 | 0 |
| Own print flow and revisions | 9 | 1 | 0 | 0 |
| External ETH context | 2 | 1 | 0 | 0 |
| Acquisition support models | 2 | 0 | 0 | 0 |
| **Total** | **66** | **14** | **10** | **5** |

Ten appearances have no supported trades in either route. Five
appear positive on both routes; **zero** remain positive on both when
the respective best day is removed, and **zero** have 20 supported
trades in both routes. Two remain positive under the largest-win
removal alone. These are descriptive fragility checks, not new trading
thresholds.

| Reused calendar | Appearances | Both-positive |
|---|---:|---:|
| July 8–20 (1,226 markets, 13 days) | 30 | 5 |
| Broad March–Dec (18,430 markets, 196 observed days) | 20 | 0 |
| May 15–July 31 (7,353 markets) | 2 | 0 |
| Feb 15–March 31 (4,182 matched markets) | 9 | 0 |
| May–Dec (12,746 markets, 135 days) | 5 | 0 |

These five calendar sets overlap substantially (only 210 unique
evaluation dates in their union); do not add sample counts.

### The five apparent dual-fee gains

All five used the same July 8–20 calendar, including one duplicate
outcome. Numbers below are modeled dollars at the historical ten-cent
debit assumption, not actual account returns.

| Research | Direct supports/wins, net | Cent supports/wins, net | Cent net without best day |
|---|---:|---:|---:|
| [M108](https://github.com/RoarStaze/KingsTrade/pull/57) 480s | 9/8 +.3270 | 1/1 +.0545 | .0000 |
| [M189](https://github.com/RoarStaze/KingsTrade/pull/87) quantity-weighted 240s | 10/5 +.8783 | 4/2 +.92495 | -.0991 |
| [M192](https://github.com/RoarStaze/KingsTrade/pull/87) weighted first | 19/13 +1.2053 | 5/3 +.97945 | -.0446 |
| [M192](https://github.com/RoarStaze/KingsTrade/pull/87) squared first | 9/8 +.3270 | 1/1 +.0545 | .0000 |
| [M199](https://github.com/RoarStaze/KingsTrade/pull/88) median experts | 4/2 +.0162 | 2/1 +.00212 | -.09988 |

M193's fixed-calendar first-opportunity variant fails the conservative
route. M205's broad coherent prior improves Brier slightly, not
repeatable earnings ([PR #91](https://github.com/RoarStaze/KingsTrade/pull/91)).
M187's deliberately impossible perfect-support diagnostic shows
knowing support alone does not repair settlement forecast error.

## Earlier frozen replications and external signals

Separate calendar replication is stronger than another fit on the
same evaluation, but the calendars below had also been examined by
KalshiEdge; these are not pristine independent prospective tests.
Different earlier stake sizes cannot be pooled with the M206 table.

- [M54–55](https://github.com/RoarStaze/KingsTrade/pull/8): the +$15.20
  fixed 480s ridge result subsequently lost $25.00 across July 21–31
  and $8.45 across September 23–30 (1,789 previously observed markets).
- [M64](https://github.com/RoarStaze/KingsTrade/pull/15) frozen depth
  pressure failed separate chronological replication; [M65](https://github.com/RoarStaze/KingsTrade/pull/16)
  fresh-print/depth model lost $32.44 on 755 replication markets.
- [M68–69](https://github.com/RoarStaze/KingsTrade/pull/19): joint value
  showed +$35.29, +$14.22 and +$5.33 across earlier blocks; immutable
  later test on 480 markets had zero qualifying entries.
- [M75/M78](https://github.com/RoarStaze/KingsTrade/pull/28): only the
  480s component was frozen and replicated; it failed. The apparent
  four-minute gains are not independently replicated.
- [M109](https://github.com/RoarStaze/KingsTrade/pull/59): independent
  source context but reused July outcomes. Direct +$2.8276; conservative
  +$0.42697 on six supports, negative without the largest win.

## What this evidence can and cannot justify

There is no repeatable economic improvement established. The bottleneck
is accurate settlement value given acquisition support and transaction
cost, not simply increasing directional accuracy or order activity.
Reusing and repeatedly selecting models on July cannot create new
independent evidence. Keep the existing frozen prospective locks
unchanged; historical experiments can still falsify explicitly distinct
causal mechanisms, but should not keep searching arbitrary weights,
thresholds or price priors. A predeclared smooth UTC time-of-day/weekend
effect is a distinct, causal calendar hypothesis rather than another
post-hoc price-band adjustment. It can be tested on the existing
broad archive without treating it as an independent test.

Exact reproducible audit SHA256:
`5e056ca3d4a60c26e940eb9080ec6bae3f7e146212145809e32d0bc72fa5c788`.
Private source reports remain private; the checked report digests and
reproducible audit code are published, not market rows or forecasts.
