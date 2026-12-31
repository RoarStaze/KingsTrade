# M124: predeclared earlier shadow evidence gate

Economic objective: identify whether prior modeled after-cost performance
can justify subsequent entries, not force trades. On the existing August
through November 480-second daily expanding calendar, retain identical
model forecasts, fees and debit cap. At each target day require at least
five earlier evaluated close-days and ten supported historical proposals
in the trailing 14 calendar days with verified receipt before day minus
30 minutes. Apply fixed extra one cent/unit friction to earlier shadow
tape; require positive net without largest win and positive worst
leave-one-day-out net. If not, abstain. The gate uses shadow proposals
irrespective of prior gate state, only settled evidence.

The original M111/M118 daily comparisons reproduced exactly. All gated
modeled returns were zero because no candidate cleared the strict
economic qualification. This avoids unsupported entry decisions but is
not profitability or an improvement in win rate. No actual execution,
live orders or promotion, repeated historical outcomes only.

```sh
python -m unittest test_king_daily_economic_gate
python king_daily_economic_gate.py --archive-root /private/archive \
  --input-manifest /private/m112_input_manifest.json --input-manifest-sha256 MANIFEST_SHA \
  --aug-report /private/m111_verified.json --later-report /private/m118_verified.json \
  --output /private/new-report.json
```
