# M95: independent lagged aggregate BTC context

Economic objective: test whether older independent perpetual open-interest and mark-price behavior adds four-minute price-versus-value information in the M90 fixed ten-cent direct fee research scenario. The [AWS Public Blockchain Data registry](https://registry.opendata.aws/aws-public-blockchain/) (accessed December 31, 2026) provides Lighter-maintained historical public aggregate hourly records; this uses only anonymous public S3 archive objects, not the trading venue's direct service, credentials, accounts or orders. Filter to the explicit BTC symbol in the aggregate hourly schema. Pin dates June 30–July 20, object names and digests; read only hour, symbol, open interest and mark price.

Use a conservative two-hour event-time buffer, require exact four consecutive hour observations, add signed one/three-hour mark return and signed one/three-hour open-interest change in the corresponding mark direction. The buffer is an availability proxy, not measured user receipt or real-time quote evidence. Compare original eight and augmented twelve features on the same matched market calendar with original earlier fit, lower-only correction, fixed net gates and settlement holding. Report support, payoff error, risk, no trade and coverage. Reused historical Kalshi outcomes, no actual fills or independent holdout. No live orders or promotion.

```sh
python king_hourly_context.py --archive-root /private/archive-root --manifest /private/manifest.json --manifest-sha256 EXACT_SHA256 --output /private/new-report.json
```

The offline archive reader requires PyArrow; no paid AWS service is invoked.
