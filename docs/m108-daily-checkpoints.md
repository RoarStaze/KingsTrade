# M108: test the first economic opportunity at two checkpoints

Economic objective: preserve the King's price/value strategy by testing whether
an earlier acceptable entry is preferable to waiting until the four-minute
checkpoint. This is an exploratory test of two checkpoints, not all opportunities
throughout the market or a reconstruction of the King's private strategy.

At each UTC day start, fit separate fixed support/conditional-win models using
only the previously settled paired markets, with a 30-minute receipt embargo
and at least 500 markets across seven days. Recompute the same M90 fee-inclusive
$0.10 debit cap at both 480 and 240 seconds, without changing the 5pp margin,
fractional grid, bankroll guard, or fee treatment. Score the same July 8–20
markets, one continuous ledger for each of early-only, late-only, first qualified
intent (even when unsupported, never retry within the market), and abstention.
A supported position remains outstanding through settlement receipt.

M104 direct fee late-only comparator reproduces exactly. On the reused archive,
first-intent had 55 supported intents, 35 wins and modeled +$1.5079 after the
direct centicent fee assumption, versus late-only +$1.2097 (48/29). The
conservative rounded-cent fee scenario was negative (-$0.0687, four supports)
for first-intent. Removing the largest modeled win leaves +$0.7173 in the
direct scenario, and removing any one day leaves positive net in that scenario.
These are not actual fills, independent validation or a profitability claim.
The exact fee route and fractional eligibility of an actual account are unknown.

Offline:
```sh
python -m unittest test_king_daily_checkpoints
python king_daily_checkpoints.py --archive-root /private/archive \
    --prior-report /private/m104_verified.json --output /private/new-report.json
```
No orders, live changes or candidate promotion.
