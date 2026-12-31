# M205 — broad coherent unconditional settlement prior

Extend M204's fixed current-only forecast to 18,430 previously examined
480-second markets across nine chronological blocks (196 UTC days).
Use original two-side predecision price prints before fee resizing,
subtract the fixed price reserve, normalize their sum, and retain the
one-side fallback. A complementary **unconditional** forecast is then
estimated using a fixed L2=30 residual with fresh-minus-prior logit and
standardized strike gap. One observation per market, no acquisition
support selection in the unconditional training or scoring. Fit only
before each block, with the existing settlement receipt embargo.

For the value comparison, retain exactly the M138 earlier-only
outcome-conditional support heads, price evidence, $0.10 modeled debit
cap, fee assumptions, and settlement replay. Only the unconditional
prior changes. Exact M138 raw reverse replay is reproduced per block
and pooled. Neither archive prints nor modeled support are actual
executable fills. Outcomes were previously used; no independent test,
live order, model promotion, or claim of realized profit.

## Unconditional forecast

| Model | Accuracy | Brier |
|---|---:|---:|
| Fresh raw | 76.4324% | .160275 |
| Coherent raw | 76.4894% | .159843 |
| Coherent offset | 76.5111% | .159870 |

Raw coherent improves Brier by .000432 (descriptive UTC-day paired
interval [-.000615,-.000253]); offset improves .000405
([-.000641,-.000163]). Both accuracy intervals include zero.
Offset accuracy is higher in April, July, August 23–30 and September,
lower in the other five blocks. The improvement is very small and
retrospective; no reliable directional gain established.

## Frozen historical value replay

| Fee | Model | Supported / wins | Modeled net | Joint dollar MSE |
|---|---|---:|---:|---:|
| Direct | Fresh reverse | 45 / 17 | -$1.0700 | .01793000 |
| Direct | Coherent raw | 0 / 0 | $0 | .01790317 |
| Direct | Coherent offset | 20 / 6 | -$0.9717 | .01790146 |
| Cent | Fresh reverse | 11 / 1 | -$0.8755 | .02391849 |
| Cent | Coherent raw | 0 / 0 | $0 | .02389078 |
| Cent | Coherent offset | 0 / 0 | $0 | .02388486 |

The direct raw and offset error intervals versus fresh reverse are
below zero, but the cent intervals span zero, and the direct offset
still loses money. The raw candidate abstains, which is not profitable
trading. Better probability scoring does not establish an economic
advantage. Reject promotion.

Report SHA256
`30768dcafcf3b808d4146701b1620d292bd19ff2fb5ba3cdac95a5ee91be94e8`.
