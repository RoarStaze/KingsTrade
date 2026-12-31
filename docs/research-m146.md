# M146: earlier-only model-versus-market disagreement correction

M143's diagnostic found conditional settlement forecast optimism, while the
M145 blanket lower-only correction did not improve broad modeled economics.
Here the fixed alternative has only two nonpositive coefficients: intercept
b0 in [-3, 0], and slope b1 in [-1, 0] on the positive amount by which the
model's supported-win logit exceeds the contemporaneous signed market
logit. The prior-only L2=30 objective uses original earlier OOF positive
maximum-joint-edge supported examples, with min 200 examples, seven dates,
and 20 of each outcome. All source labels must be received strictly before
the next block's 30-minute embargo. Never increase any raw probability.
Reproduce unchanged M137 control and M145 scalar qualifications and replay;
compare the exact same stricter qualified blocks, no parameter or target
selection, no changes in price, support estimate, modeled fee routes, risk,
budget, holding, or threshold.

| Fee route / matched markets | Baseline supported/wins/net | Scalar | Excess-logit |
|---|---:|---:|---:|
| cent / 12,746 | 3/0/-.2940 | 1/0/-.1000 | 1/0/-.1000 |
| centicent / 15,550 | 71/38/-.4464 | 25/9/-1.1284 | 23/8/-1.0741 |

The excess-logit variant is slightly less negative than the scalar direct
case but materially worse than the original matched baseline. It does not
improve the direct-case joint-net error (.147407 vs .146601 original), and
both routes remain negative. This is a fixed reused historical support proxy
experiment, no actual fills or independent profitability proof. No model
promotion or order action.

Preregistration SHA256
`2851010658a2fb7f831ba038743fba69f907309d8e2c25344681e78dbc8551d5`;
private report SHA256
`8dc922d8504379cfcecf655721e66804e8e674012ff8cdf76fe8393d42a010e3`.

```bash
python king_disagreement_calibration.py --archive-root "$ARCHIVE_ROOT" \
 --prior-report "$M137_REPORT" --scalar-report "$M145_REPORT" \
 --output "$PRIVATE_REPORT"
```
