# Milestones 8-12 Completion Report

Date: 24 December 2026

## Status

Milestones 8, 9, 10 and 12 are complete. The Plotly portion of Milestone 11 is complete. Native Power BI and Tableau workbooks could not be authored or validated because Power BI Desktop and Tableau Desktop/Reader are not installed. Power BI theme/Power Query assets and a Tableau TDS data source are prepared. No native workbook is represented as complete.

## Data standardization and database

- Acquisition range: 1 December 2016 through 22 December 2026.
- Acquired Main Board sessions: 2,483, with 2,483 ZIP/CSV pairs; 1,876 legacy and 607 UDiFF sessions. One additional SME sample CSV was processed.
- Source rows: 5,857,224. Standardized rows: 5,842,989. Invalid or duplicate rows recorded: 14,235; this includes 14,018 missing-series and 217 invalid-OHLC findings. No duplicate-key rows were found in the final issue breakdown.
- Suspicious close/previous-close ratios: 222 review-only flags retained in the clean output.
- Optional source omissions were preserved as nulls. No raw archive, raw CSV, old standardized sample, database schema or Milestone 7 downloader was changed by this work.
- Database load: 5,842,989 rows read, 5,836,008 inserted and 6,981 skipped as existing conflicts.
- Reconciliation: 5,843,001 total database rows. All standardized keys exist in the database and shared key values match. Twelve pre-existing database-only sample rows remain, all with null series and linked to missing-series quality records (nine on 5 July 2024 and three on 8 December 2026). Analytics exclude invalid-series rows. Database status: `RECONCILED_WITH_12_RETAINED_INVALID_SAMPLE_ROWS`.

## Analysis and signals

The analytical engine includes returns, SMA/EMA, Wilder RSI, MACD, rolling volatility, volume ratio, trend, drawdown and risk context. Explainable BUY/HOLD/SELL signals provide component reasons and invalidation levels. Strategy execution starts on the next available session and includes 10 bps fee plus 5 bps slippage per side.

Historical generation completed for 7,560 equity symbol/series combinations, producing 5,307,460 signal-history records and 7,560 latest signal summaries. The strategy is long when close is above SMA50; signal is evaluated at close and exposure starts next session.

## Application and BI exports

The local Plotly application provides symbol search, date ranges, candlesticks and overlays, volume, RSI/MACD, signal explanation, comparison and backtest views. A live PostgreSQL payload check with RELIANCE and TCS returned 733 observations through 22 December 2026 and a two-security portfolio payload.

Generated BI exports:

- `data/processed/bi/market_overview.csv`: 2,483 daily rows.
- `data/processed/bi/security_performance.csv`: 7,560 rows.
- Power BI assets: `powerbi/EquityIntelligenceTheme.json`, `powerbi/MarketOverview.pq`, and usage notes.
- Tableau asset: `tableau/MarketOverview.tds` and usage notes.

Native Power BI/Tableau workbook creation, refresh and visual validation remain an external action requiring the corresponding desktop software. The project includes no `.pbix`, `.pbip` or `.twb` output.

## Verification

- Automated test suite: **15 passed**.
- BI theme JSON and Tableau TDS XML were parsed successfully.
- Historical signal build completed with exit code 0 and wrote its signal report.
- BI export completed with exit code 0 and reported the expected 2,483 and 7,560 row counts.
- Database reconciliation was read-only; no database schema changes were made.

## Resume and reproducibility

Re-run standardization and the idempotent price load using the project commands documented in the architecture and README. Signal history is resumable and checks completed per-security outputs against source row counts and latest dates before reuse. BI exports can be regenerated with:

```powershell
.\.venv\Scripts\python.exe -B -m src.analysis.build_bi_exports
```

Run tests with:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests
```

Milestone 7 acquisition resume instructions remain in the README and `reports/milestone7_acquisition_report.md`.
