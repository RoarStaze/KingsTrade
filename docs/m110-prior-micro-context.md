# M110: earlier-data coefficient priors for daily value forecasts

Economic objective: determine whether earlier independent 480-second evidence
improves a 240-second candidate's conditional after-cost value without
overfitting the sparse matched population. Each fee scenario reconstructs
the same earlier auxiliary archive under that scenario's exact debit cap.
The fixed M102 auxiliary prior applies to the common eight standardized
features and intercept; the six independent trade microstructure priors
are zero. Fixed penalty 10; no hyperparameter search. Compare prior versus
no prior at eight and fourteen inputs, same earlier-only daily training,
same both-side price margin, support proxy and no-trade comparator.

Both original M109 comparator tapes reproduced exactly. On the reused July
direct fee scenario, the external model had +$2.8276 on 62 supported entries
(30 wins); external with prior gave +$0.3249 on 27 (19 wins). Common prior
gave -$0.2283, versus +$0.3316 common without prior. Conservative external
prior lost $0.1966, versus +$0.42697 without prior. The prior reduced
drawdown but not modeled net and is rejected as a profit improvement.
These are previously observed historical outcomes, not actual fills,
an independent holdout, live profitability, or model authorization.

```sh
python -m unittest test_king_prior_micro_context
python king_prior_micro_context.py --archive-root /private/archive \
  --manifest /private/micro_manifest.json --identity /private/micro_identity.json \
  --prior-report /private/m109_verified.json --output /private/new-report.json
```
