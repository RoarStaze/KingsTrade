# M72: direct supported-payoff model

Economic objective: compare direct estimated net settlement value to the acquisition-conditioned factorization, avoiding unnecessary dependence on two probability models for the joint estimate. Target per proposed unit is the historical public-print-supported settlement payoff minus the original fee-inclusive acquisition cost, or zero without support. Both contract sides are represented, and per-market weights prevent two-sided opportunities from doubling a market's importance. A single fixed standardized ridge regression (alpha 50) is trained on the identical earlier M70 pooled history and eight input features; its predictions are bounded to feasible net payoff.

The conditional settlement net margin from M70 remains an independent 5-point safety gate. The direct estimate must also exceed the unchanged joint margin and fit the original ten-contract/quarter-Kelly/2% simulated risk budget. No threshold tuning, early exits or forced entries. The report compares the fixed factored incumbent and no-trade baseline on the same reused partitions, includes market-balanced payoff error differences, day-cluster uncertainty, entry support, net returns, drawdown and positive-margin diagnostics.

Public-print support is not an actual fill. This is not an independent holdout, live trader or model promotion. Use the previously verified private M70 inputs; reports belong outside the checkout.

```sh
python king_direct_payoff.py --archive-root /private/archive-root --output /private/new-report.json
```
