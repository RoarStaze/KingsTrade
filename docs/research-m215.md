# M215 — selection uncertainty on reused July results

Economic objective: assess whether the best apparent historical settlement
profit clears uncertainty when compared with other related variants on the
same dates. No model fitting, new archived data, trading action, or fee/risk
changes.

Motivation: [Halbert White, A Reality Check for Data Snooping (2000)](https://onlinelibrary.wiley.com/doi/10.1111/1468-0262.00152)
describes evaluating the best selected method against a benchmark while
recognizing repeated use of historical data. This diagnostic uses an
independently implemented, simple centered circular-day-block bootstrap
inspired by the abstract, not a reproduction of the paper's exact test.

The exact M108/M189/M192 aggregate reports supply the ten original
fee/variant appearances used in M211: five under each fee assumption, all
on the same 1,226 matched July 8–20 markets. The daily net vectors are
aligned and rounded only to the existing five-decimal dollar precision.
Eight vectors are unique; duplicates stay together. Every zero-trade day
remains included. The predeclared no-trade benchmark is $0.

For each of 100,000 resamples, draw circular blocks of one or three UTC
days, using the same indices for all ten vectors. Subtract each vector's
observed total from its resampled total. Compare the maximum centered
total to the best observed total. The selected-only tail uses only that
best candidate's centered total. Subtracting the 95th percentile maximum
deviation from every observed total gives descriptive simultaneous lower
bounds for this limited family.

| Day block | Selected-only tail | Joint maximum tail | Best simultaneous lower bound |
|---|---:|---:|---:|
| 1 | 14.42% | 14.60% | -$1.0645 |
| 3 | 15.63% | 15.99% | -$0.9901 |

Best observed hypothetical net +$1.5079 under direct-centicent M108.
All ten individual and simultaneous lower bounds are negative under
both block lengths. The observed best result is consistent with
substantial historical sampling uncertainty even in this limited
comparison. The joint tail is **not** a probability that the strategy
is profitable, nor a formally calibrated p-value for the full search:
only 13 already examined dates, hundreds of earlier research choices
not represented, approximate dependence assumptions and modeled print
support rather than confirmed fills. It cannot establish independent
evidence and does not justify promotion. No-trade still returns $0.

Specification SHA-256 `7cae21300b9c7ecff16d95a01e7241af69117fabd77a22a1bcf8b269070a0d00`.
Report SHA-256 `7d28b851e650fcd6f77e1ac21410f2fd78df2bb64a76d7df80f9e1245bef9889`.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python king_selection_uncertainty.py \
 --m108-report /private/m108_verified.json --m189-report /private/m189_verified.json \
 --m192-report /private/m192_verified.json --output /private/m215_new.json
```
