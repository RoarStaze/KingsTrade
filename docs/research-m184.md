# M184: frozen February-to-March contract momentum stress

Freeze all eligible February labels before March 1 minus the 30-minute
receipt embargo; no March model updates. Same M183 market anchor features
and earlier common support heads, raw matched March forecast exact.
Existing reused historical print-support proxies, no actual fills or
independent test.

| Fee / model | Accuracy | Supported/wins | Modeled net |
|---|---:|---:|---:|
| Direct raw | 75.434% | 1/0 | -$0.0962 |
| Direct intercept | 75.382% | 1/0 | -$0.0962 |
| Direct momentum15 | 75.833% | 2/1 | -$0.0390 |
| Direct momentum60 | 75.347% | 3/0 | -$0.2911 |
| Direct acceleration | 75.694% | 3/2 | +$0.1118 |
| Conservative acceleration | 75.472% | 1/0 | -$0.0967 |

Direct acceleration without largest win −$0.039; improvement over
intercept +.3125pp, paired day-cluster interval −.1734 to +.8031pp,
Brier interval spans zero. One concentrated positive historical
stress but not reliable under both fee assumptions. No promotion,
no live order or margin changes. Private report SHA256
`9d8bbeecee7f4e3b305716419823fb4f7f891020ab5471e9644ae8c792bc1157`.
