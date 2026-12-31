# M214 — fixed intent bankroll-cap sensitivity

The initial balances in historical papers were hypothetical, not actual
account balances. Prior capped research used a $2,000 starting balance with
a ten-cent maximum debit and existing quarter-Kelly/2% bankroll risk screen.
This diagnostic checks whether its previously selected July intents would
still be accepted under the same screen at two generic small hypothetical
starting balances. It is not a recommendation to fund an account, a new
strategy, or evidence of an executable fill.

Exact M108/M189/M192 cohort and original replay controls were reproduced:
1,226 previously examined markets, same original choices, estimated
probability, support label, prices, quantities, fee scenarios and time.
A blocked intent is skipped, with no alternative choice or resizing.
An accepted supported intent updates the simulated balance only at
settlement; the original frozen path's timing is retained. No new
forecast inputs, thresholds, prices or fill labels.

| Fee / fixed variant | $2,000 original supported/wins, modeled net | $5 scenario supported/wins, modeled net |
|---|---:|---:|
| Cent / M108 early | 1/1 +$0.0545 | 1/1 +$0.0545 |
| Cent / M108 first | 4/2 -$0.0687 | 4/2 -$0.0687 |
| Cent / M189 quantity | 4/2 +$0.92495 | 1/0 -$0.0974 |
| Cent / M192 quantity first | 5/3 +$0.97945 | 2/1 -$0.0429 |
| Cent / M192 squared first | 1/1 +$0.0545 | 1/1 +$0.0545 |
| Centicent / M108 early | 9/8 +$0.3270 | 9/8 +$0.3270 |
| Centicent / M108 first | 55/35 +$1.5079 | 49/35 +$2.1047 |
| Centicent / M189 quantity | 10/5 +$0.8783 | 10/5 +$0.8783 |
| Centicent / M192 quantity first | 19/13 +$1.2053 | 19/13 +$1.2053 |
| Centicent / M192 squared first | 9/8 +$0.3270 | 9/8 +$0.3270 |

The $3 scenario rejected every frozen intent across all ten appearances.
The small-balance restriction changes two previously positive conservative-
fee results to losses. It also happens to remove six losing supported
intents in the direct-fee M108 first-opportunity variant. That increase
is a retrospective path sensitivity, not new predictive evidence.
The single conservative win is duplicated across variants. These are
the same examined July markets whose price-envelope stress and single-day
concentration previously failed M211 and M206. Do not infer that changing
starting balance, placing orders, or resizing the strategy creates an edge.
No-trade remains $0 and live rules are unchanged.

Prespecified comparison SHA-256 `930dde87e52c6ca6a3e10c133e795cac869b379786c7f44213b7c83d5c49fdd0`.
Private aggregate report SHA-256 `9f8943879ce6507162fbdbb6c617b35cd6880458def5347cb6deb08fcfdaa807`.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_bankroll_audit.py \
 --archive-root /private/normalized --m108-report /private/m108_verified.json \
 --m189-report /private/m189_verified.json --m192-report /private/m192_verified.json \
 --output /private/m214_new.json
```
