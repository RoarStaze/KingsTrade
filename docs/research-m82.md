# M82: fixed four-minute selected-intent attribution

Economic objective: identify whether deviation from predicted settlement profit comes from acquisition support or conditional settlement forecasts. Pin and exactly reproduce the original M75 and M77 reports before reconstructing the four-minute-only original factorized decision tapes with unchanged costs, margin, sizing and settlement holding. Reconcile every block's intent, supported and win counts, net, expected and spent against its original report. No policy changes.

For an intent of quantity q, predicted support s, supported win probability p, modeled cost c, observed support S and settlement W, expected payoff is q*s*(p-c). Proxy actual payoff is q*S*(W-c). Split the difference into q*(S-s)*(p-c) (support deviation) plus q*S*(W-p) (settlement deviation). Report identical accounting by fixed price bins and side, number of days and sparse flags, alongside the original drawdown and no-trade baseline. A descriptive arithmetic decomposition is not causal or actual fill evidence. Static and expanding blocks overlap and must not be combined as independent samples. No selection or orders.

```sh
python king_paired_attribution.py --archive-root /private/archive-root --m75-report /private/m75_verified.json --m77-report /private/m77_reverified.json --output /private/new-report.json
```
