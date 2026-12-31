# M122: complementary independent trade-flow inputs

Economic objective: test whether two separate markets' size-flow
imbalances identify valuable decisions that a single source misses.
Earlier label-free correlation inspection on the first 10 collected
calendar dates (732 overlapping checkpoint grids) showed strong
5/30/60-second price-return correlations (.782/.961/.981) and weak
size-imbalance correlations (.047/.114/.054). Therefore fix the new
feature vector before reading outcomes: existing explicit Hyperliquid
14 inputs plus three Lighter size imbalances, not duplicated returns.
Compare common8, Lighter14, explicit14 and combined17 on exactly the
M119 matched universe and daily training calendar, same fixed fees and
ten-cent debit, both-side margins and holding policy. Exact M119
tapes must reproduce; no model/threshold/feature search, no trading
or model promotion. Reused historical outcome and public-print support
proxies do not establish actual or independent live profitability.

```sh
python -m unittest test_king_combined_flow_compare
python king_combined_flow_compare.py --archive-root /private/archive \
  --source-grid-manifest /private/m119_input_manifest.json --source-grid-manifest-sha256 GRID_SHA \
  --lighter-features /private/m109_features.json \
  --prior-report /private/m119_verified.json --prior-report-sha256 PRIOR_SHA \
  --output /private/new-report.json
```

## Observed historical results

All M119 comparator tapes reproduced exactly on the same 1,573 matched
markets, 932 evaluated. Direct modeled common +$0.7620, Lighter
+$3.1634, explicit −$0.3990, combined +$1.5047 on 49 supported entries
(23 wins). Combined net without its largest win is −$0.7354.
Conservative common −$0.0991, Lighter +$0.52745, explicit −$0.39585,
combined +$0.13006 (9/2), negative without its biggest win. Distinct
flow may contain useful information, but this fixed combined recipe
did not beat Lighter and lacks reliable economic evidence.
