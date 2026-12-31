# M96: independent earlier BTC minute context

Economic objective: test a higher-frequency external aggregate position/leverage signal for four-minute value compared with M90's original support-conditioned probabilities and previous hourly context. Use the [AWS Public Blockchain Data registry](https://registry.opendata.aws/aws-public-blockchain/) (accessed December 31, 2026) Hyperliquid-maintained aggregate asset context archive, not a direct exchange service or account. Pin June 30–July 20 UTC data objects and digests; select only BTC minute oracle, midpoint and open-interest fields. Off-grid or unaligned clock records are excluded and counted, never rounded or imputed; duplicate valid times are rejected. Missing days remain missing.

Reuse M61's fixed two-minute event-time buffer and six consecutive minutes, side-signed log basis, five-minute basis change and open-interest change signed by midpoint direction. Availability buffer is not observed receipt. Compare matched earlier fit/calibration and later four-minute markets in original M90 direct-fee ten-cent hypothetical policy, identical 5-point joint/conditional margin, one-intent, fixed risk and settlement holding and earlier-only correction. No model or threshold selection. Report missing context, matched coverage, modeled supported payoff, error and abstention. Reused outcomes, not independent or actual fills. No orders/promotion.

```sh
python king_minute_context.py --archive-root /private/archive-root --manifest /private/manifest.json --manifest-sha256 EXACT_SHA256 --output /private/new-report.json
```
