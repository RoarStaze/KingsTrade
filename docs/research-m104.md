# M104: fixed causal daily expanding transfer comparison

Economic objective: test whether the same value methods remain robust under predetermined daily refitting, without hindsight-based training-window choice. Starting UTC July 8 through July 20, fit only market rows closed and received before that day's midnight minus the existing 30-minute settlement receipt embargo. Require at least 500 matched earlier examples across seven days. Use strictly prior M98 auxiliary archives for both transferred models. Score the following UTC day, with no model or threshold changes based on day outcomes.

Concatenate the independently prior-fitted daily scores and run one continuous hypothetical paper ledger, not a reset after each profitable or losing day. Compare 240-only, pooled transfer and auxiliary coefficient prior on identical markets, fixed ten-cent direct fee cap and quantity-dependent support, joint and conditional safety requirements, one position, no retry, settlement receipt. Report modeled net, payoff error, support/wins, drawdown and day/major win concentration alongside no trade. These are reused historical archives, public prints are not actual fills, and no order or promotion occurs.

```sh
python king_daily_transfer.py --archive-root /private/archive-root --output /private/new-report.json
```
