# M106: offline identity check for independent source research

Economic objective: identify a potentially useful independent price/value discrepancy
signal without silently joining an unidentified market. The King’s private signal
is unknown. No economic or promotion claim follows from this source audit.

The AWS Open Data registry [archive](https://registry.opendata.aws/aws-public-blockchain/)
and [provider research description](https://repost.aws/articles/ARHvHW0NszQx67-yn5Lf408w/exploring-lighter-data-analyze-perpetual-futures-activity-with-aws-public-blockchain-datasets)
describe a public historical analytics dataset. The private June 30, 2026
pilot projected only market ID, timestamp, price and trade type from historical
transactions and compared hourly medians against the same dataset's explicit BTC
hourly marks. No account data was collected. One candidate (market 1, divide
integer prices by 10) matched 24 of 24 hours within 1%, median relative error
0.077%. This is an **inferred historical series**, not an authoritative listing ID.

`infer_market(aggregates, marks)` accepts preaggregated (UTC hour, median raw
price, trade count) rows per market and a full set of 24 explicit BTC marks.
It searches scale powers 0–8 and requires at least 20 hourly differences
within 1%, median difference at most 0.5%, and a unique candidate. Missing
reference coverage or ambiguity abstains. Recheck daily before using the
series. Run `python -m unittest test_king_source_identity` to verify synthetic
identity, ambiguity and missing coverage. Never infer an execution venue,
actual receipt time or fills from this audit.
