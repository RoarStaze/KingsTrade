# M100: fixed direct budget-scaled payoff

Economic objective: directly estimate expected net payout on the M90 hypothetical ten-cent all-inclusive budget rather than optimize probability alone. Earlier target is observed print-support indicator times the quantity-scaled settlement value minus debit, divided by the fixed ten-cent cap. Unsupported proposals have zero proxy payoff. Standardized Ridge (alpha 50) with original eight earlier inputs plus log of deterministic proposed quantity, one total weight per market and no fit sweep. Clip the predicted total dollar payoff to feasible payout/loss bounds and convert to net expected dollars per unit.

Keep the earlier factorized conditional outcome probability as an independent five-point safety gate, require the direct estimate to meet the same five-point net margin, and preserve original per-unit ranking, quantity cap, risk budget and settlement hold. Compare with the original factorized model, earlier global correction and no trade on identical historical July calendars; no new direct regression calibration or threshold selection. Report matched budget-payoff error and realized modeled net/risk. Reused overlapping support-proxy outcomes are neither an independent holdout nor actual fills. No orders or promotion.

```sh
python king_budget_payoff.py --archive-root /private/archive-root --output /private/new-report.json
```
