# M90: all-inclusive ten-cent hypothetical debit cap

Economic objective: compare the four-minute earlier-only correction at a hypothetical fixed $0.10 debit cap rather than assuming one fixed quantity. For each contract side and fee scenario, solve the maximum .01-contract grid quantity with price plus modeled fees at or below the cap and quantity no greater than ten. The grid and fee routes are modeled assumptions, not verified account or series order eligibility. Retain the same per-unit joint and conditional economic margins and risk budget; rank eligible sides by the original per-unit net edge. Recompute support using the proposed quantity at the same historical print-based price, not a ten-contract support assumption.

Compare the M89 conditional direct centicent and conservative cent-rounded scenarios, with the original fixed earlier calendar and lower-only correction. No fee-route or threshold optimization. One position at a time, no retry, hold to settlement receipt. Report net, spend, supported quantity, largest proposed debit, drawdown, and no trade. These are reused historical target/print proxies, not an actual fill or independent validation. No live orders or promotion.

```sh
python king_debit_cap.py --archive-root /private/archive-root --output /private/new-report.json
```
