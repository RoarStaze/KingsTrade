# M70 — Fixed multi-month joint-value generalization

Economic objective: test whether substantially broader historical training supports stable acquisition-conditioned value estimates compared with a single recent month. All input archives are private, previously studied historical material. The fixed cohort inputs and hashes cover February–July training, with July-only comparator, and distinct chronological evaluation blocks in August, September and November. Use a 30-minute receipt embargo before the August training boundary. Use only the common normalized pretrade schema and Binance strike-distance proxy available throughout these archives; no independent book feature is required. This is a new fixed benchmark, not a retuning of M68 or M69's frozen USD-reference model.

Both comparators use the same market-balanced M68 fixed regularized acquisition/conditional-win models, the fixed ten-contract paper economics, five percentage points joint and conditional minimum, risk cap and no-trade baseline. The descriptive positive joint EV accounting is separate from the stricter research rule. No threshold selection, later retuning, actual fills, independent outcome holdout, order access or promotion.

Run on the directory containing the exact authorized historical input files named by the module. The code verifies every input digest, chronology, pair identity, common feature semantics and unique market before fitting:

```sh
python -m king_pooled_joint --archive-root /private/archives --output /private/m70.json
```

Do not publish archive contents, models or results.
