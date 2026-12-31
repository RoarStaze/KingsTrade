# M74: nonlinear joint value

Economic objective: test whether interactions between the same 21 prior market/BTC features improve net price-value estimation relative to M73's regularized linear probability models and abstention. Use exactly the same verified, earlier training rows. One histogram gradient boosting classifier estimates support; another estimates settlement win conditional on support. Each uses 100 iterations, seven maximum leaves, minimum 200 samples per leaf, L2 20, learning rate .05, disabled early stopping and fixed seed 74. Each requires at least 500 examples and 50 of each class; retain the original market-balanced weights. No tuning on later partitions.

Both use identical joint and conditional economic margins, fee-inclusive print-based proposed costs, ten-contract capped risk and holding until settlement receipt. Compare the four previously observed blocks with matched support/settlement and joint-payoff errors, paired day uncertainty, supported hypothetical P&L/drawdown, and the no-trade baseline. Support is not a fill, and reused markets are not independent validation. No live orders or promotion.

```sh
python king_nonlinear_joint.py --archive-root /private/archive-root --output /private/new-report.json
```
