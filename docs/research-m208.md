# M208 — October/November calendar transfer diagnostic

M207's UTC time-of-day/weekend hypothesis produced a small directional
change on broader historical data but worsened Brier and lost after
modeled fees. Test the calendar mechanism on different, already
examined archived October/November dates (not a pristine holdout).
The exact M169, M170 and M171 reports were reconstructed from the
existing SHA-checked 5,120-market futures normalized archive and
byte-matched to their earlier digests.

The archive has no size-specific acquisition-support evidence or
original side-last prints. Therefore apply the same predetermined
calendar features (UTC sine/cosine at decision and weekend) to the raw
fresh market logit, with L2=30. This is an adapted clock mechanism,
not a transfer of M207's exact fitted model. Compare exact M171 raw
and earlier-only intercept scores, and two fixed fit protocols:
expanding earlier-only by block and frozen fit on the 1,517 earlier
matched markets before the first qualified October 20 block. Both
use the existing receipt embargo. No threshold search or trade
simulation. Exact M171 target matches: 3,320 markets over 37 UTC
days; six chronological blocks.

| Forecast | Accuracy | Brier |
|---|---:|---:|
| Fresh raw | 74.2169% | .168922 |
| Intercept | 74.5783% | .168545 |
| Clock expanding | 74.6386% | .168688 |
| Clock frozen | 74.6386% | .168794 |

Both clock forecasts gain only two equivalent correct calls over
intercept, but worsen Brier. Descriptive paired UTC-day accuracy
interval versus intercept: expanding [-.2921,+.4164] percentage
points; frozen [-.3936,+.4989]. Both Brier intervals span zero.

| Month (decision UTC) | Markets | Intercept accuracy | Expanding clock | Frozen clock |
|---|---:|---:|---:|---:|
| October | 856 | 74.4159% | 74.8832% | 74.8832% |
| November | 2,464 | 74.6347% | 74.5536% | 74.5536% |

The gain does not persist in November. No consistent forecast
improvement, no economic evidence and no reason to keep tuning the
clock basis on reused outcomes. No trade policy, live change, actual
order or model promotion.

Exact private report SHA256:
`28290f0eb4e244f8de73781c4eec74f225791c2bbc064c54042964125ba43491`.
M169, M170, M171 original comparator digests exactly reconstructed:
`55a43d7c0c9b7a476fe36f40b9d35ecc04b1d1889915928aac8e3cf8d6bd408d`,
`e4c2423ffb5a5f82f4acc028f776a4a9f7dd211a618970c69da7ca582cb23810`,
`2b1747d8df69e92ebbe9ac2b4dd3f0ab5a23c1fba77dd0e604565c8c0ea2f954`.
