# M102: earlier auxiliary coefficient-prior adaptation

Economic objective: test transfer without treating earlier 480-second observations as 240-second examples. On each M101 earlier four-minute training population, standardize the common eight inputs with its market-balanced sample weights. Fit an auxiliary-only fixed C=.05 logistic model in this common space on the strictly earlier M98 480-second source. Adapt the target weighted binary likelihood with a fixed penalty 10 times the squared distance to auxiliary coefficients, including intercept. Fit support and supported-win stages separately; no hyperparameter search and no correction retuning. Require both classes.

Compare original 240-only, pooled transfer and coefficient-prior uncorrected on identical M101 expanding earlier receipt-embargo calendar and valid targets. Same ten-cent hypothetical direct fee cap, proposed quantity support, five-point joint/conditional safety, one position and receipt hold. Report supported net, drawdown, paired payoff error and largest-win concentration against abstention. Reused overlapping historical support proxies are not actual fills or independent evidence. No orders or promotion.

```sh
python king_transfer_prior.py --archive-root /private/archive-root --output /private/new-report.json
```
