# M94: guarded offline prospective paper scoring

This research-only evaluator operationalizes M93's immutable Jan 25–29 UTC test (score not before Feb 1 UTC) without acquiring any market data or exposing a trading path. Before data reads it requires the fixed calendar to have completed, verified independent capture and source authorization supplied by an operator, original hash-only manifest, exact private model lock and source hashes. An external rights and provenance check is required; the command flags are not evidence themselves.

Use two independently retained, private, pinned input files:
- Observation envelope keys `policy` (KING240_DEBIT10_V1), `provenance_sha256`, and `rows`. Each row is label-free with keys `ticker,close,checkpoint,sealed_at,feature_available_at,quote_end,btc_end,btc_available_at,provenance_sha256,p,stale,sigma,market,full,pre_prints`. Times are UTC Unix seconds. Capture is independently sealed from checkpoint to strictly before checkpoint+1s, before the support window. Preprints cover the original event interval [checkpoint−15, checkpoint), and includes actual receive clocks before seal. BTC source and quote timestamps must be verified independently and align to the same original point-in-time features. The evaluator recomputes preprint VWAP, direction/volume, movement, age and per-side last price, and rejects mismatches. Each raw print has `id,side,yes,no,qty,event,received,block`; prices/quantity are exact decimals and block is false.
- Outcome envelope has the same keys, with rows `ticker,close,receipt,y,post_complete,post_available_at,post_prints,provenance_sha256`. Preserve the original [checkpoint+1, checkpoint+5) future same-side print support window; complete zero-volume observation is distinct from missing evidence. Receipt must be after close and at or before the score boundary. Market identities, times and hashes must match; no duplicate or protected markets.

Report the frozen baseline/corrected fee routes and no-trade comparator, with matched coverage, net, spend, wins, drawdown, day uncertainty and additional cost-only sensitivity. A primary research gate requires locked coverage and at least 30 supported intents and positive modeled net. It does not authorize promotion, orders or actual fill inference. No network, credentials, collection or real orders. Synthetic tests use fake records only.

```sh
python king_debit_offline.py --private-lock /private/lock.json --observations /private/observations.json --observations-sha256 VERIFIED_SHA --outcomes /private/outcomes.json --outcomes-sha256 VERIFIED_SHA --source-authorization-verified --independent-capture-verified --output /private/new-report.json
```

Do not run on actual data unless lawful source access and independent capture are established by the operator after the date guard. Do not query the protected interval or alter existing prospective campaigns. Continue historical research independently.
