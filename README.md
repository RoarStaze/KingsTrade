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

Status: prospective paper research; real-money execution is not implemented.

## Prospective paper research

- [Cumulative paper report](https://github.com/RoarStaze/KingsTrade/blob/paper-state/PAPER_REPORT.md)
- [Append-only paper journal](https://github.com/RoarStaze/KingsTrade/blob/paper-state/paper_journal.jsonl)
- [Paper workflow](https://github.com/RoarStaze/KingsTrade/actions/workflows/paper.yml)

The frozen model is pinned to the first prospective session. Scheduled sessions are bounded, best-effort GitHub Actions runs, not a guaranteed continuous feed. All trades are simulated. Disable the workflow in Actions to stop scheduling. State is public in this repository; do not add credentials or account data. The model artifact expires March 2, 2027; preserve or replace it only with a separately identified research cohort.

## Graphical dashboard

Static read-only site in `docs/`. To publish it, open Settings → Pages, choose Deploy from a branch, select `main` and `/docs`, then Save. The site reads the public `paper-state` journal every 30 seconds and displays only reconstructed paper results. No exchange credentials or order submission. Dashboard checks run on changes to the dashboard; the browser and GitHub Pages deployment must be verified independently.

Run the dashboard accounting tests with `node tests/dashboard/test.mjs`.
