# M160–M162: structural and sequential forecasts

Existing historical aggregate evidence only. No independent holdout,
new retrieval, protected outcomes, actual fills, orders, or promotion.

## M161: 480s-to-240s within-contract trajectory

Use only earlier 480-second checkpoint feature evidence at the later
240-second checkpoint, add signed changes in market logit and normalized
strike gap to the current eight inputs. Earlier snapshot settlement and
print-support labels never enter the trajectory features. Reproduce exact
M108 late-only controls and daily earlier coverage on 1,226 paired target
markets with 30-minute receipt embargo.

| Fee / method | Direction accuracy | Supported/wins | Modeled net |
|---|---:|---:|---:|
| Direct factorized base | — | 48/29 | +$1.2097 |
| Direct factorized trajectory | — | 88/42 | -$0.3143 |
| Direct raw reverse | 85.40% | 9/3 | -$0.3349 |
| Direct common anchor | 85.56% | 10/7 | +$0.3526 |
| Direct trajectory anchor | 85.15% | 13/9 | +$0.4029 |
| Conservative factorized base | — | 3/1 | -$0.1232 |
| Conservative factorized trajectory | — | 10/2 | +$0.03175 |
| Conservative raw reverse | 85.40% | 3/1 | -$0.09528 |
| Conservative common anchor | 85.56% | 2/1 | +$0.13102 |
| Conservative trajectory anchor | 85.15% | 1/0 | -$0.0991 |

Small conservative factorized trajectory gain disappears without the
largest win (-$0.46825); direct factorized trajectory loses and direct
trajectory anchor is worse than base. Forecast accuracy also declines
relative to common anchor. Not robust. No changes to production policy.

Private report SHA256
`d0f2f5cb730dd1f29fb21766843880720742c01eddfc2375df9dd599e6e7643d`.

## M162: prior-only structural location calibration

The observed normalized strike-gap median varied across historical
blocks (.074 in March, 1.826 in August 1–22, .091 in August 23–30).
Its sign agreed with the market's side 89.48%, 64.55%, and 92.49%,
respectively. This indicates feature-domain drift, not proven data-source
or strike errors. Use only the previous seven calendar decision days,
minimum 192 rows over three days, to subtract the median drift of
normalized structural gap from market-implied Gaussian z. Prior feature
history contains no outcome data. No fitted target labels, no trading
policy, no selection of windows by profitability.

| Route / 480s matched diagnostic | Raw gap accuracy | Corrected gap accuracy | Raw quote accuracy |
|---|---:|---:|---:|
| Direct feasibility (17,956) | 68.11% | 71.83% | 76.43% |
| Conservative feasibility (17,928) | 68.06% | 71.78% | 76.40% |

Direct corrected-minus-raw gap gain +3.726pp (paired day-cluster
interval +2.730 to +4.687pp), Brier .229837 to .195821.
Corrected-minus-raw market change -4.603pp (interval -5.517 to -3.748pp);
raw market Brier .160430. Conservative route similar. This corrects
part of the bias but still fails the predeclared forecast gate against
both baselines, so no economic followup or promotion is justified.

Private M162 report SHA256
`fb70b9327ee1efd953f4f394b8d3ced14babdc4c3f582446f449ec7e02b1e5a2`.

## M160: broad fixed structural ablation

A standardized strike gap alone (normal zero-drift probability or fixed
earlier gap-only logistic) is markedly weaker than the fresh market.
A fixed unit market-logit anchor plus only the strike gap preserves the
strong baseline direction signal but still loses in both fee routes.
Exact M158 raw and factorized controls reproduced.

| Fee / model | Accuracy | Supported/wins | Modeled net |
|---|---:|---:|---:|
| Direct raw quote | 76.43% | 45/17 | -$1.0700 |
| Direct gap normal | 68.21% | 10,315/4,952 | -$123.8867 |
| Direct gap logistic | 69.80% | 9,996/3,155 | -$180.2038 |
| Direct gap anchor | 76.46% | 58/24 | -$0.8907 |
| Conservative raw quote | 76.40% | 11/1 | -$0.8755 |
| Conservative gap normal | 68.16% | 7,877/3,091 | -$161.08466 |
| Conservative gap logistic | 69.74% | 8,391/2,192 | -$207.84573 |
| Conservative gap anchor | 76.40% | 14/1 | -$1.0636 |

No standalone strike-gap forecast or anchor is robust. The increased
number of simulated acquisitions from gap-only models is misleading:
neither model has economically useful calibrated probabilities. This
is a historical downside diagnostic, not a real loss or recommendation.

Private M160 report SHA256
`c4e58ad6651a3eaf1da19a88911897bad29c8303ec9db016de4f46eda098e92f`.
