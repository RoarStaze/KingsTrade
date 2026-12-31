# M87: matched fresh-print versus lagged quote proxy

Economic objective: determine whether the four-minute fresh-print economic proxy transfers when the only entry reference is the earlier completed quote candle. Use the exact July paired archive at the four-minute checkpoint. Recover historical lagged YES ask from stale midpoint plus half spread and NO ask from its complementary bid. Verify consistency and price bounds; these older quotes are not current executable asks. Use only the original earlier quote-path features (signed stale logit and path trend, unsigned spread, dispersion, volume and fee-inclusive cost) for the separately fixed lagged model. Both use one-cent reserve and later same-side print-volume support evaluated at their own hypothetical prices, not actual fills. Keep identical eligible sides/markets in both models.

Fit both acquisition and conditional models only on original M75 prior dates with original fixed regularizer, fee-inclusive margins, paper quantity cap and settlement holding. No threshold changes or selection. Report later supported hypothetical net, payoff calibration and risk, matched historical average price and print-support differences and abstention. Different acquisition reference and features mean results do not isolate a causal price effect. Reused targets are not independent; no live trade or promotion.

```sh
python king_print_quote_bridge.py --archive-root /private/archive-root --output /private/new-report.json
```
