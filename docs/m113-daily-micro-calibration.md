# M113: earlier out-of-fit conditional calibration

Economic objective: correct overconfidence in supported value opportunities
using only daily model predictions and their settlement receipts available
before the target day, with the existing 30-minute purge. M105 five-day,
100-observation minimum and M83 nonpositive correction are unchanged.
Both daily M109 comparators reproduce exactly; compare original and
corrected probabilities on identical jointly qualified target days, holding
the fee, ten-cent debit cap, opportunity margin and settlement rule fixed.

Direct fee qualified July 14–20. External before correction +$2.3293
(45 supported, 22 wins), corrected +$0.7922 (18 supported, 9 wins).
Drawdown fell from $0.7514 to $0.3739, but removing the largest win leaves
only +$0.0016 and omitting the largest positive day makes the result
negative. Common corrected +$0.3666 versus uncorrected +$0.1241.
Conservative fee only one day qualified, too sparse; correction abstained.
No reliable economic improvement, actual fills, independent holdout, or
model promotion. These calendar outcomes were previously observed.

```sh
python -m unittest test_king_daily_micro_calibration
python king_daily_micro_calibration.py --archive-root /private/archive \
  --manifest /private/micro_manifest.json --identity /private/micro_identity.json \
  --prior-report /private/m109_verified.json --output /private/new-report.json
```
