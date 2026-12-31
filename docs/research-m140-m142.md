# Fixed drift weighting, friction sensitivity and retained book/flow research

Historical **modeled** acquisition support and fees only. No actual fills,
account results, independent prospective evidence, orders or promotion.

## M140: a fixed one-month recency model

Economic objective: test whether historical value calibration is harmed by
old regimes. Reproduce the M137 broad factorized model exactly on the same
nine fixed 480-second blocks and 18,430 previously used markets. Change only
market weights in the earlier-only fixed logistic fits: one-month exponential
half-life at the block's training cutoff, normalized separately to original
support and supported outcome total weights. No threshold or feature
selection; unchanged fee cases and settlement holding. Continuous results:

| Modeled fee | Original supported/wins/net | Recency supported/wins/net |
|---|---:|---:|
| cent | 7/1/-.53520 | 5/1/-.34090 |
| centicent | 77/41/-.57010 | 54/25/-1.32890 |

Recency reduced some losses under the conservative assumption but increased
the direct-case loss. No continuing economic edge; recency changed the
direct-case joint error only marginally (.145897 vs .145900), not profit.

Spec SHA256
`ec3752f08827fb1a059788b63fe29530660acd0b800316b505728393968753b9`;
report SHA256
`2e747dc1f10358062735e807553b3b9c6839e8f775eb73970d617fc6d0f359a6`.

```bash
python king_recency_weighted.py --archive-root "$ARCHIVE_ROOT" \
 --prior-report "$M137_REPORT" --output "$PRIVATE_REPORT"
```

## M141: fixed friction diagnostic on the small M136 gain

No refit, no selection, no changed historical decisions. Apply fixed
one/three/five cents per supported unit additional modeled cost to the
recorded M136 later-block economic outcomes (sum disjoint blocks only).
The small direct-case Lighter joint-state gain of +$0.6887 on 20.24
supported contract units becomes +$0.4863, +$0.0815, and -$0.3233,
respectively. Break-even additional cost is about $0.0340 per unit.
The conservative cent case is already -$0.87210 and worsens with added
friction. These are arithmetic sensitivity scenarios, never execution
prices, actual fees, fills, or profit. No reliability qualification.

Spec SHA256
`2f071f145f6d95fbf2298bc7eaa965522e9e3bdafa39e3db437c7e82610ff6ec`;
report SHA256
`d143eb244346a1fc0200d0719b84cd8f4eb54091512d8a314ed7865892f5d585`.

```bash
python king_joint_friction.py --prior-report "$M136_REPORT" --output "$PRIVATE_REPORT"
```

## M142: separate frozen cross-calendar book + flow test

The original M132 calendar lacked sufficient coverage after source access
was interrupted. **Without any new source requests**, use the earlier
retained public aggregate book archive, plus the existing Lighter
features and previously authorized historical market evidence. Fit on fixed
August 1–7 (659 matched markets, seven dates, receipt strictly before
August 8 minus 30 minutes). Score only the fixed September 25–30 overlap
of retained M86 book and M118 Lighter/source markets, 575 matched markets,
six days. Reproduce the 145 existing target-hour objects and 97,153 valid
snapshots, no invalid; all 576 target book-grid features. Unlike M132, this
is a separate frozen train/target hypothesis defined by available source
coverage, not the originally incomplete evaluation.

Compare common 8, book 12, flow 14 and combined 18 inputs with the same
original fixed model/thresholds, fee cases, cap and hold. Fixed 17-second
predecision source cutoff, 30-second max book age, top1/5/20 level imbalance
and prior minute top5 change. No new label retrieval or parameter choice.

| Fee route | Common supported/wins/net | Book | Flow | Combined |
|---|---:|---:|---:|---:|
| cent | 0/0/0 | 8/3/-.28320 | 7/3/+.04120 | 22/9/+.09102 |
| centicent | 0/0/0 | 34/18/-.43480 | 40/24/+.08850 | 79/41/-.52790 |

The tiny flow-only positives both turn negative without the largest win.
Combined also loses without its biggest win in the cent route and loses
outright on the direct route. No repeatable benefit from combining the
two retained external sources is established, even though this secondary
experiment could actually be completed. Do not confuse it with M132 or
promote a model. The target labels have been used in previous work.

Spec SHA256
`4bb4d58293be89558cd99af7c9825fa1beac118dd5286dd3a8ba417f1d8f0a52`;
target feature SHA256
`bc1d8592b71a171ecdd7ed878cb3ec6c12897d76d79f6a00c67611463e8f64bd`;
private report SHA256
`0637d63acb4a2f6e1b75b3709a00f81ca899d3165ac89ea8a576a22acc551975`.

```bash
# Local-only already-validated LZ4 archive; pinned lz4 dependency required.
python king_frozen_book_flow.py features --manifest "$M86_MANIFEST" \
 --output "$SEPT_BOOK_FEATURES"
python king_frozen_book_flow.py evaluate --archive-root "$ARCHIVE_ROOT" \
 --aug-book "$M132_PARTIAL_FEATURES" --aug-lighter "$M111_FEATURES" \
 --target-book "$SEPT_BOOK_FEATURES" --target-sha256 "$SEPT_BOOK_SHA" \
 --inputs "$M112_MANIFEST" --output "$PRIVATE_REPORT"
```
