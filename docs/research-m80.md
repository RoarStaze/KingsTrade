# M80: coherent three-state paired acquisition-conditioned model

Economic objective: test whether a single joint distribution estimates contract settlement value better than the M75 factorization at each timing opportunity. Fit standardized fixed multinomial logistic regression (C=.05) on the original eight earlier inputs with market-balanced weights. State zero is no public-print support, one supported loss, two supported win. Require at least 20 of each state. Derive support mass from states one and two, and conditional winning probability from state two divided by support mass. Preserve the fixed joint and conditional fee-inclusive margins.

Use M75's original fixed paired partitions and M77's expanding blocks, only earlier matched labels with the same receipt requirements. Compare original factored and single joint model on identical targets at 480, 240 and first eligible checkpoint against abstention, without threshold/model selection. Preserve fixed ten-contract budget, no retry and settlement holding. Report matched payoff error, wins, net, drawdown and positive-margin diagnostics. Previously examined historical support is not a fill or independent holdout. No real orders/promotion.

```sh
python king_paired_joint_state.py --archive-root /private/archive-root --output /private/new-report.json
```
