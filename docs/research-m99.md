# M99: frozen transfer payoff concentration

Economic objective: distinguish the M98 modeled gains from rare settlement outcomes. Verify the original report digest and reproduce all earlier fits, correction offsets, matching and economic results before reconstructing unchanged 240-second baseline/transfer and corrected tapes. Reconcile net, support and win counts, spend and expected value. Apply the same fixed price-band and payoff decomposition as M91, including biggest winning trade, modeled net after removing it and leave-one-day-out range across all market days. These are diagnostic counterfactuals, not alternative trade policies.

Keep the two historical calendars separate because their outcomes overlap. No changed gates, quantity selection, forecast model, support label or new fit selection. Historical support proxies are not real fills, and reused outcomes are not independent validation. No actual orders or promotion.

```sh
python king_transfer_attribution.py --archive-root /private/archive-root --prior-report /private/m98_verified.json --output /private/new-report.json
```
