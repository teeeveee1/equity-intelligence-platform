# Milestones 8-12 Architecture and Reproduction

## Data flow

1. `reports/milestone7_acquisition_manifest.csv` defines the expected Main Board sessions and archive-member hashes. The Milestone 8 runner requires every successful manifest CSV, checks SHA-256 and trade date, and stops on missing/unexpected Main Board inputs.
2. `src.cleaning.milestone8_pipeline` standardizes one source at a time into `data/processed/market/by_source/`. Each file has a JSON lineage sidecar. Valid files are reused on rerun; raw files are read only. `data/processed/market/quality/` contains the file manifest, row issues and summary report.
3. `database.load_milestone8_prices` inserts bounded batches into the existing `public.daily_prices` table using its established composite conflict key. It does not run DDL.
4. `src.analysis.technical_engine` computes indicators from chronological, per-security observations. App, signal and BI analytics use the project security-master equity series EQ, BE, BZ, SM, ST and SZ, excluding fixed-income cash-market instruments. The Plotly service fetches only the requested security/date span plus a 365-calendar-day warm-up from PostgreSQL.
5. `src.analysis.build_signal_history` produces historical per-equity-series signal CSVs and current signal/strategy rows. `src.analysis.build_bi_exports` creates compact daily market and security comparison exports.

## Quality handling

- Trade dates must equal the Milestone 7 expected session date. Symbols and series must be present. OHLC must be nonnegative, present, and satisfy `high >= max(open, low, close)` and `low <= min(open, high, close)`. Negative volume or turnover is invalid.
- Duplicate keys are `(trade_date, source_segment, symbol, series)`; duplicate rows after the first are excluded from standardized outputs and documented.
- Close / previous-close ratios below 0.1 or above 10 are review-only flags. They remain in the standardized output unless another validation rule rejects them.
- Absent optional fields remain null. No values are synthesized. Legacy two- and four-digit years parse using the source timestamp, not a filename-derived guess.
- Raw CSV hashes are compared with the Milestone 7 archive-member hashes. Row-level issues retain source filename, trade date, row index, issue type and symbol.

## Indicator definitions

- Daily return: `close[t] / close[t-1] - 1` within each symbol/series.
- Cumulative return: `close[t] / first observed close - 1`.
- SMA 20/50/200: trailing simple means with a full-window warm-up.
- EMA 12/26 and MACD signal EMA 9: `adjust=False`, with missing output during the minimum-period warm-up.
- RSI 14: Wilder RMA of gains and losses, seeded with the first 14-observation simple average. All-gain windows return 100; all-loss windows return 0.
- Historical volatility: sample standard deviation of the trailing 20 daily returns, annualized by `sqrt(252)`; unavailable until 20 return observations exist.
- Drawdown: close relative to the running high-water mark. Volume ratio compares volume with the trailing 20-session mean.

## Signal and backtest rules

- A transparent signed vote uses three conditions: close above SMA 50, MACD above its signal, and RSI from 50 inclusive to 70 exclusive. Negative votes are close below SMA 50, MACD below its signal, and RSI below 40. Score range is -3 through +3. `BUY` is +2/+3, `SELL` is -2/-3, otherwise `HOLD`.
- Confidence is `abs(score) / 3 * 100`, a rule-agreement strength score rather than a probability. Each signal stores the indicator explanation, 20-session volume confirmation/contradiction, volatility and drawdown context, and invalidation conditions. Incomplete warm-up rows are `HOLD` with zero strength.
- Single-security backtest strategy: long at the next session when the previous close is above SMA 50, otherwise cash. Fees are 10 bps and slippage 5 bps on entry and exit. Results compare with buy-and-hold. When a comparison security is selected in the app, the portfolio backtest equal-weights active SMA50 positions across the selected securities and compares against an equal-weight daily benchmark. Portfolio costs apply to weight changes. Sharpe assumes a zero risk-free rate and 252 sessions.
- Daily close/previous-close returns are not adjusted for dividends, splits, rights issues or other corporate actions. Historical strategy statistics are descriptive and do not guarantee future results. Current security-master coverage may omit delisted instruments.

## Commands

From the repository root, with the configured PostgreSQL server running:

```powershell
python -B -m src.cleaning.milestone8_pipeline
python -B -m database.load_milestone8_prices
python -B -m src.analysis.build_signal_history
python -B -m src.analysis.build_bi_exports
python -B -m src.app.server
```

Run the tests with `python -B -m pytest -q -p no:cacheprovider tests`. The app listens only on `127.0.0.1:8050`. Configure PostgreSQL values in the ignored `.env` file using `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD`. The existing database must already contain the `daily_prices` table and its established unique key; these milestones do not create or alter that schema.
