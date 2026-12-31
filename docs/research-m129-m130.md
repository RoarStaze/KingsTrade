# M129–M130: reverse factorization of acquisition and settlement value

Economic objective: use all earlier known settlement labels to estimate
unconditional market outcome probabilities, then explicitly account for
different historical print-support probabilities on winning and losing sides.
The incumbent factorizes as P(S) and P(W|S). The research challenger instead
estimates P(W), P(S|W), P(S|L), then derives

- P(S) = P(W)P(S|W) + (1-P(W))P(S|L)
- P(W|S) = P(W)P(S|W) / P(S)
- expected net per proposed unit = P(S) × (P(W|S) - inclusive unit cost).

For unconditional settlement, normalize side-oriented market, gap, and
external context to YES, omit the side-specific cost, use one market-balanced
label and enforce exact complementary YES/NO probabilities. Separate support
models use the original full side inputs including cost and group weight
within each known outcome stratum. All fits are fixed standardized logistic
C=.05, require sufficient earlier labels and support states, and never condition
a prediction on the target settlement label. Original value/risk/settlement
holding rules and both modeled fee cases are unchanged.

M129 applies this fixed method on M119's matched July 240-second common and
explicit-source daily cohort, and M111's August 480-second common and inferred
Lighter cohort. Same chronological cutoff, settlement receipt embargo,
and no-trade control. All original comparator replays were reproduced exactly.

| Cohort | Fee case | Common incumbent / reverse | Source incumbent / reverse |
|---|---|---:|---:|
| July (932 markets, 11 days) | cent | -$0.09910 / -$3.58483 | -$0.39585 / -$3.21764 |
| July | centicent | +$0.76200 / -$2.37980 | -$0.39900 / -$1.75040 |
| August (1228 markets, 14 days) | cent | $0 / +$0.24550 | +$0.08000 / -$0.07421 |
| August | centicent | -$0.15880 / +$0.28660 | +$0.27120 / +$1.09350 |

August source reverse generated 115 modeled supported opportunities, 60 wins,
+$1.0935 after modeled centicent fees, versus 30/22 and +$0.2712 for incumbent.
It retained +$0.6425 excluding its largest win but had larger drawdown
($1.1014 vs $0.2699), negative conservative-fee net, and worsened joint payoff
MSE on every cohort/fee comparison. July source reverse reached 85.52%
unconditional directional accuracy while losing money. This is not a robust
improvement; the August positive is a conditional result, not actual fills.

M129 preregistration SHA256
`658891853f259fe2681cd1796f78b2f985b2ba656663e6edebd36ccf252d9813`;
private report SHA256
`7b75c9e296536beac3577235ea0222da6d26e06d65c17b6befc0db2a6a85963f`.

```sh
python king_reverse_factorization.py --archive-root "$ARCHIVE" \
 --july-source-grid-manifest "$JULY_MANIFEST" --july-lighter-features "$JULY_LIGHTER" \
 --august-lighter-features "$AUGUST_LIGHTER" --july-report "$M119_REPORT" \
 --august-report "$M111_REPORT" --output "$PRIVATE_REPORT"
```

M130 is an unchanged replication on the three fixed later M118 historical
blocks. Use only earlier matched settlements with receipts preceding each
day by 30 minutes, no model or gate tuning. Compare common and inferred-source
models with both fee cases, same support proxies, and exact incumbent comparator
replay. No new protected data or actual orders; no live promotion.

## M130 results

All six fee/block original comparator replays reproduce exactly, with complete
later target cohorts (755 + 759 + 480 = 1,994 markets). Net modeled settlement
returns (incumbent / reverse):

| Later cohort | Fee case | Common | Inferred-source |
|---|---|---:|---:|
| Aug 23–30 | cent | $0 / -$0.09400 | +$0.00150 / -$0.19400 |
| Aug 23–30 | centicent | -$0.20920 / +$0.00950 | -$0.07950 / -$0.33220 |
| Sep 23–30 | cent | $0 / -$0.53273 | -$0.39180 / -$1.62313 |
| Sep 23–30 | centicent | -$0.10580 / -$0.08950 | -$0.60760 / -$0.53260 |
| Nov 28–Dec 2 | cent | $0 / $0 | $0 / +$0.04320 |
| Nov 28–Dec 2 | centicent | -$0.19270 / +$0.05690 | -$0.14920 / +$0.16950 |

The reverse inferred-source centicent scenario's disjoint later blocks
sum to -$0.6953 (original -$0.8363); the reverse cent scenario sums to
-$1.77393. The earlier August positive did not establish a repeatable edge.
Keep the previous live state unchanged. Neither route nor candidate is
promoted. Both fees remain conditional stress assumptions. These are
historical simulations given print support, not verified execution.

M130 preregistration SHA256
`18c32bd2648b0f1496f5ea5fa02623fb8d4eeee48223aa4e36f0811bf8f9af4b`;
private report SHA256
`4c25d45543b70003cabef0f9f141de1d82cb3b1bfbcbff4670fece6980d0e602`.

```sh
python king_reverse_replication.py --archive-root "$ARCHIVE" \
 --input-manifest "$M112_INPUT_MANIFEST" --prior-report "$M118_REPORT" \
 --output "$PRIVATE_REPORT"
```

## M131 matched directional diagnostic

The reverse model also did not improve the direction estimate. Compare the
raw fresh-market signed logit at the same target, using the same market and
first-available-side orientation as the M129 unconditional diagnostic. No
refitting or changes to the economic replay.

| Matched cohort | Fresh-market accuracy / Brier | Reverse common | Reverse external |
|---|---:|---:|---:|
| July 240s (932) | 86.27% / .097562 | 85.30% / .101606 | 85.52% / .102323 |
| August 480s (1228) | 75.65% / .168899 | 74.27% / .170803 | 74.76% / .171065 |

The result is identical under the two modeled fee routes because the
unconditional model excludes fee cost. These matched historical forecasts
provide no evidence of accuracy or consistent economic improvement.
The private directional report was reproduced byte for byte.

Preregistration SHA256
`574e8310f78dd807ac4bb3dea6fb785fe6cf590873fab39f1faa027054aaec5a`;
report SHA256 `abdb16f422e0e010040860e06250ab19eb53f9fcd51d5535c4589a6cb6e1a89c`.

```sh
python king_reverse_directional_diagnostic.py --archive-root "$ARCHIVE" \
 --july-source-grid-manifest "$JULY_MANIFEST" --july-lighter-features "$JULY_LIGHTER" \
 --august-lighter-features "$AUGUST_LIGHTER" --prior-report "$M129_REPORT" \
 --output "$PRIVATE_REPORT"
```
