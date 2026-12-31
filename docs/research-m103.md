# M103: fixed auxiliary-prior static calendar sensitivity

Economic objective: check whether the M102 prior-adaptation improvement remains under the M98 original and alternate static earlier training boundaries, without changing model penalties or choosing a profitable later block. Verify and reproduce M102 exactly, train the same auxiliary prior and fixed target adaptation only on earlier rows, freeze through both later blocks for each calendar. Keep original 240-only and pooled alternatives, fee-inclusive ten-cent cap, five-point joint/conditional margin, no trade and settlement hold. No correction retuning.

Report same matched target counts, supported net, drawdown, paired payout-error diagnostics, largest win concentration and leave-one-day-out. Reused overlapping historic market labels are not independent; public print support is not a fill. No real orders or promotion.

```sh
python king_prior_calendar.py --archive-root /private/archive-root --prior-report /private/m102_verified.json --output /private/new-report.json
```
