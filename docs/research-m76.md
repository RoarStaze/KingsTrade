# M76: frozen paired-entry cost and day uncertainty

Economic objective: evaluate fragility of M75's previously scored first-opportunity policy without changing a single decision. Verify its original private report digest, reproduce its exact report and reconstruct the first-intent tapes with the original fit and risk constraints. Reconcile intent/support/win counts, spend and net before stress. On each original block independently, subtract 0, 1, 3 and 5 cents per supported contract from the frozen net payoff. This is an additional cost-only stress, not a new limit, fee formula or support estimate. Zero support remains zero payoff and additional cost.

Report each UTC-day total including days without entries, daily sign counts, total net, leave-one-day-out range and, with at least five days, an exploratory 2,000-resample day-block total-net interval with fixed seed. Few days and reused historical outcomes limit inference. Preserve abstention comparator; no new policy selection, trade or promotion.

```sh
python king_paired_stress.py --archive-root /private/archive-root --prior-report /private/original-m75-report.json --output /private/new-report.json
```
