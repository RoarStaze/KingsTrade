# M114: one-contract exposure cap sensitivity

Economic objective: assess whether the microstructure candidate's historical
net depends on a large number of cheap contracts. Limit quantity to one
contract without changing the all-inclusive ten-cent debit ceiling, fee
route, 0.01 grid, both-side expected-value safety margins, or holding policy.
Recompute costs and public-print support for the new amount, refit using
earlier daily populations, and compare the same matched markets. This
is one fixed sizing hypothesis, not optimization over multiple caps.

On the reused July direct-fee scenario the independent source model's
one-contract cap produced the same 62 supported/30 wins, +$1.7204 versus
+$2.8276 uncapped; largest win fell from $2.2401 to $0.9573. Without that
largest win, the capped result remains +$0.7631 (uncapped +$0.5875).
Conservative rounded-cent capped +$0.52675 (five supported, two wins),
versus +$0.42697 uncapped (six supported, two wins), but negative after
removing the largest win. Lower absolute modeled net with greater
direct-route resistance to one large win is a tradeoff, not a reliable
profit claim. No actual orders, true fills, independent holdout or promotion.

```sh
python -m unittest test_king_micro_unit_cap
python king_micro_unit_cap.py --archive-root /private/archive \
  --manifest /private/micro_manifest.json --identity /private/micro_identity.json \
  --prior-report /private/m109_verified.json --output /private/new-report.json
```
