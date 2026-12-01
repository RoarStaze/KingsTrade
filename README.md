# KingsTrade

Independent BTC 15-minute prediction-market research project inspired by value betting. Paper only until independently validated. No claim of profitability.

## Architecture
Python 3.11+, SQLite, local dashboard. Reuse compatible KalshiEdge historical data without modifying that project. Compare calibrated baseline and market-relative models using chronological splits. Use executable asks and explicit fees, not midpoint fills. Default to settlement. No martingale.

## Milestone 1
- Validate timestamped forecasts, quotes, settlement and fee data.
- Evaluate both sides using net expected payout minus all entry costs.
- Compare fixed fraction and quarter-Kelly sizing, capped at 2% of bankroll as an experimental default.
- Replay chronologically with one position per market, no future information and conservative liquidity assumptions.
- Report net P&L, drawdown, calibration, coverage and uncertainty.
- Require prospective paper validation before considering live execution.

Status: specification only; trading engine not implemented yet.
