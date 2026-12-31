# M79: lagged minute quote acquisition-conditioned proxy

Economic objective: test whether an acquisition-conditioned four-minute price-value method can transfer to a distinct, previously examined longer calendar without pretending minute candles are fresh trades or fills. Reuse exact M24/M28 archives and M56 chronological fit/validation/later receipt embargo. Decision features use strictly prior candle ends at minus 60 and 120 seconds. Worst next-minute quote at plus 60 is an outcome support screen only, not an input. Restrict evaluation to pairs with both support observations, disclose exclusions and never infer missing support as zero.

The fixed quote model uses signed logit and midpoint change, spread, signed logit times spread, and fee-inclusive cost. The four-minute challenger also sees the stored eight-minute BTC vector (four minutes older than the decision), specifically structural logit, normalized strike gap and three returns, and short/long volatility ratio. No eight-minute current BTC features enter the eight-minute model. Both have fixed support/conditional logistic fits, matched earlier market weights and the original ten-contract capped settlement-holding policy. Compare fixed eight/four and first qualifying intent, quote-only and augmented four-minute variant, no-trade baseline, net/brier/payoff uncertainty, without tuning. No new independent holdout or live orders.

```sh
python king_quote_conditioned.py --rows /private/synchronized_rows.json --quotes /private/horizon_quotes.json --output /private/new-report.json
```
