# M202 — complementary predecision price prior (research only)

M200 used each side's last recorded precheckpoint trade as a conditional
settlement prior. The two asynchronous prints need not sum to one. Here
we test normalization of their unreserved prices before resizing for
fees. This makes the **prior** complementary, not the eventual
acquisition-conditioned settlement forecasts: support events differ
by side. If just one side is present, retain the M200 raw side prior.

No changes to the fixed earlier-only support fit, regularization (L2=30),
seven residual features, fee routes, $0.10 modeled debit cap, price
support proxy, receipt embargo or hold-to-settlement replay. Exact
M200 controls reproduced on every broad block and on the pooled daily
240s comparison. These archives and outcomes were examined previously;
this is not independent validation, executable quotes, actual fills,
live trading or a model promotion.

| Cohort | Fee | M200 last offset | M202 normalized offset | M202 net |
|---|---|---:|---:|---:|
| Broad 480s, 18,430 markets | direct | 5 / 4 wins, +$0.1313 | 7 / 4 wins | -$0.0671 |
| Broad 480s | conservative cent | 0 / 0 | 0 / 0 | $0 |
| Late 240s, 1,226 markets | direct | 4 / 2 wins, -$0.0669 | 5 / 3 wins | +$0.0163 |
| Late 240s | conservative cent | 0 / 0 | 0 / 0 | $0 |

Both raw variants have no qualified historical entries. Original
two-side availability: 18,018/18,430 broad and 1,068/1,226 late markets.
Direct broad conditional Brier .15967811 → .15967258 and joint dollar
MSE .01790895 → .01790519; the paired descriptive UTC-day interval for
the normalized offset versus the original combined VWAP offset is
[-.00003697, -.00000474]. The direct late joint dollar MSE changes
.04284602 → .04284034, with the interval versus VWAP spanning zero.
The change is extremely small; cent routes abstain, broad returns get
worse, and the late result has only five supported entries and is
below the original factorized comparator (+$1.2097 on 48 supports,
itself unproven on reused July outcomes). No consistent after-cost
advantage: reject promotion.

Exact report SHA256
`abd8825cba99095fc64ed61d07e3b848171a2ad238ced6aec56ba6464e803705`.
The private historical scorecard is retained separately from GitHub;
the repository contains the reproducible research script and tests,
not raw source data.
