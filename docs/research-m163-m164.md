# M163–M164: prior-only structural gap correction tests

Existing historical print support proxies and reused settlement outcomes only,
not actual fills or independently held-out validation. No new sources,
protected labels, live order paths, or promotion.

## M163: corrected strike gap in a unit market-prior anchor

Use the M162 label-free median location correction separately for every
historical training and target decision day. Only strictly earlier feature
clocks enter the rolling seven-day window; common earlier outcome-conditional
support heads, fixed L2=30 market-offset models, same M90 fixed debit and
fee scenarios. Reproduce all M162 raw forecast/coverage and matched
controls before considering models. November fails original four-day
target minimum after correction availability matching and remains excluded
from all model comparisons, not selected by its outcomes.

| Route / model | Direction accuracy | Brier | Supported/wins | Modeled net |
|---|---:|---:|---:|---:|
| Direct raw quote | 76.504% | .160117 | 41/15 | -$0.9730 |
| Direct uncorrected gap anchor | 76.496% | .160134 | 49/18 | -$1.1619 |
| Direct corrected gap anchor | 76.479% | .160091 | 75/34 | -$0.7829 |
| Conservative raw quote | 76.467% | .160364 | 11/1 | -$0.8755 |
| Conservative uncorrected gap anchor | 76.458% | .160377 | 13/1 | -$0.9666 |
| Conservative corrected gap anchor | 76.441% | .160336 | 14/3 | -$0.6325 |

Direct 17,669 matched; conservative 17,641. Corrected anchor reduces
modeled losses relative to raw and uncorrected anchors but does not
demonstrate net profit. Direct corrected-minus-raw directional gap
-0.0255pp (day-cluster interval -0.1614 to +0.1082pp); Brier interval also
crosses zero. No proven improvement in overall forecasting skill.
Report SHA256 `9a08afd211deb8277e2f7b222d8454f00882e75a8fc92890646c838acd8c3a91`.

## M164: robust location and scale alignment

Use prior seven UTC decision days, >=192 prior rows across >=3 days,
median and MAD of gap vs market-implied Gaussian z. Map gap location and
scale to prior market-implied z; no labels or fitted target outcome in
transformation. Exact M162 match and comparator scores reproduced.

| Route / model | Accuracy | Brier | Log loss |
|---|---:|---:|---:|
| Direct raw market | 76.434% | .160430 | .486891 |
| Direct raw structural | 68.105% | .229837 | .883519 |
| Direct location-only | 71.831% | .195821 | .677325 |
| Direct location+scale | 71.642% | .190091 | .597106 |
| Conservative raw market | 76.397% | .160673 | .487549 |
| Conservative raw structural | 68.056% | .230180 | .884781 |
| Conservative location-only | 71.776% | .196110 | .678264 |
| Conservative location+scale | 71.586% | .190353 | .597842 |

Direct 17,956 and conservative 17,928 matched.
Direct affine-minus-location Brier −.005729 (day-cluster interval
−.007879 to −.003774), but accuracy lower by .189pp.
Both remain materially below raw market; predeclared forecast gate
fails, so no trading-policy followup or promotion.
Report SHA256 `4ade5115bf8a308d73c30753dfb6c28ee267a293da0d2a56e469d73a5171bf31`.
