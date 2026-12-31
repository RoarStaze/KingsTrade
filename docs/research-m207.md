# M207 — causal UTC calendar regime hypothesis

The M206 audit found every dual-fee historical positive concentrated
in the same July dates, and no robust out-of-sample return. A different
hypothesis is that predictable liquidity and information regimes
vary with the UTC day and week. Test one predetermined smooth clock
basis: sine/cosine of actual predecision UTC time and weekend indicator.
No search over time windows or entry thresholds.

Use the exact same 18,430 original 480s matched historical markets,
196 days, earlier-only chronological fits and receipt embargo as M205.
Append the three clock features to the fixed M205 coherent current
unconditional offset, retain L2=30 and unchanged M138 acquisition
support likelihoods and replay. Verify exact M205 forecast scores and
all three historical replay controls. This is reused outcome research,
not an independent holdout or actual fill evidence.

| Forecast | Accuracy | Brier |
|---|---:|---:|
| Fresh raw | 76.4324% | .160275 |
| Coherent offset | 76.5111% | .159870 |
| Clock offset | 76.6088% | .159879 |

Clock adds 18 equivalent correct calls over coherent offset, but the
descriptive day-paired accuracy interval [-.0380,+.2335] percentage
points spans zero. The Brier change is +.0000090 with an interval
[-.0001042,+.0001249], not an improvement. Clock accuracy is higher in
five blocks, unchanged in one and lower in three.

| Fee | Coherent offset | Clock offset | Net without largest win (clock) |
|---|---:|---:|---:|
| Direct | 20/6 wins, -$0.9717 | 65/32 wins, -$0.4540 | -$0.6664 |
| Cent | 0/0, $0 | 1/0, -$0.0948 | -$0.0948 |

Joint dollar MSE is slightly worse versus coherent offset in both
routes (.01790470 vs .01790146 direct, .02388848 vs .02388486 cent).
Both day-paired error intervals span zero. More modeled supported
trades with a smaller direct loss is not profitable trading or a
reliable predictor improvement. Reject promotion; no live changes.

Exact report SHA256:
`59f38eeded3d9b92f61ce065bf49ebae7a9579f4db7b169a42e0d2299a94b317`.
