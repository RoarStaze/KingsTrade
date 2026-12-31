# M211 — frozen July opportunity cost-envelope stress

Economic objective: determine whether earlier apparent hold-to-settlement
profits are sensitive to the source's own conservative cost proxy. This
is a measurement stress, not a new predictor, execution strategy or
independent validation.

The [pinned #511 producer](https://github.com/RoarStaze/KalshiEdge/blob/613a2a46a27408281e2d6f4f11ff13bf9b64cb6e/src/kalshi_edge/bootstrap/public_btc_horizons.py)
constructs the paired July source with earlier candles and predecision
trades. Its [fresh trade summary](https://github.com/RoarStaze/KalshiEdge/blob/613a2a46a27408281e2d6f4f11ff13bf9b64cb6e/src/kalshi_edge/bootstrap/public_btc480_fresh.py)
widens the bid/ask proxy around recent trade extrema and earlier spread.
Thus the archived row bid/ask fields are conservative cost envelopes,
**not contemporaneous executable book quotes**. The separate
[print evidence producer](https://github.com/RoarStaze/KalshiEdge/blob/613a2a46a27408281e2d6f4f11ff13bf9b64cb6e/src/kalshi_edge/bootstrap/public_btc480_print_support.py)
uses prior side prices and aggregates the subsequent +1 to <+5-second
prints. The normalized evidence does not establish queue priority or
our own fill.

Reproduce M108/M189/M192 exact prior-only daily fits, selected policy
replays and frozen tape counts, net, spend, quantity and drawdown on
1,226 previously examined July 8–20 markets. Keep the chosen side,
time and historical support label fixed. Stress the originally
supported side's last-price-plus-one-cent proxy by taking the greater
of its original price and the corresponding normalized side envelope
(YES ask; NO 1 minus bid).

Two arithmetic sensitivities: first preserve original quantity, noting
possible violations of the historical $0.10 total debit cap. Second,
reduce quantity as needed to respect that cap at the stressed cost,
without ever increasing quantity or adding any originally unsupported
intent. Both use the original modeled fee routes. Neither is a new
bankroll replay or a claim we could execute. Unchanged no-trade reference
is $0.

| Fee | Frozen earlier rule | Original net | Fixed quantity stress | Capped quantity stress |
|---|---|---:|---:|---:|
| Direct centicent | M108 480 | +.3270 | +.2919 | +.3092 |
| Direct centicent | M108 first | +1.5079 | +.7469 | +.6571 |
| Direct centicent | M189 quantity late | +.8783 | +.6126 | +.2599 |
| Direct centicent | M192 quantity first | +1.2053 | +.9045 | +.5691 |
| Direct centicent | M192 squared first | +.3270 | +.2919 | +.3092 |
| Cent | M108 480 | +.0545 | +.0545 | +.0545 |
| Cent | M108 first | -.0687 | -.0904 | -.0706 |
| Cent | M189 quantity late | +.92495 | +.7058 | +.3320 |
| Cent | M192 quantity first | +.97945 | +.7603 | +.3865 |
| Cent | M192 squared first | +.0545 | +.0545 | +.0545 |

All figures are hypothetical modeled dollars, not realized P&L.
For the direct M108 first policy, the envelope raises prices for 39
of 55 originally supported intents, by an average 2.77 cents over all
55 (maximum 21.5 cents). Keeping quantity unchanged would exceed the
debit cap on 26. At the cap the modeled +$1.51 becomes +$0.66 and
removing the best day yields -$0.0571. The corresponding cent route
is negative. For M192 quantity first the cap-stressed direct gain
is +$0.5691 and cent +$0.3865; after removing the best day the cent
route is -$0.0446. M189 quantity late is likewise negative under
both routes after removing best day. M108 480 and M192 squared first
are the same outcomes; the cent route contains one supported winner
and no independent confirmation. This stress does not revisit the
separate M199 median-expert candidate.

Price proxy differences materially erode the apparent returns, but
this is not evidence that the envelope is the actual price. Nothing
here establishes reproducible profit, and no live rule, threshold,
order or candidate promotion is changed.

Private aggregate report SHA-256:
`f3c772d1afdb7a2c0cd216996a584c081225909279a2bb326b416a5aa52ed8f7`.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_envelope_stress.py \
  --archive-root /private/normalized --m108-report /private/m108_verified.json \
  --m189-report /private/m189_verified.json --m192-report /private/m192_verified.json \
  --output /private/m211_new.json
```
