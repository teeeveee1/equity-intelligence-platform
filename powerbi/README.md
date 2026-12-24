# Power BI starter files

`MarketOverview.pq` loads the actual `market_overview.csv` generated from PostgreSQL. `EquityIntelligenceTheme.json` supplies the warm charcoal / cream theme and restrained directional colors. Related prepared tables are `security_performance.csv` and signal outputs under `data/processed`.

Power BI Desktop was not detected on this machine, so no PBIX/PBIP report has been opened, authored, or validated here. To finish the report locally:

1. Run `python -B -m src.analysis.build_bi_exports` after loading `daily_prices`.
2. In Power BI Desktop, create a blank report, import `EquityIntelligenceTheme.json`, and replace the local path at the top of `MarketOverview.pq`.
3. Add the query and the security/signal tables from their generated CSVs. Use `trade_date` as the date slicer and `symbol` / `series` as security filters.
4. Build overview cards from security count, turnover, advancers and decliners; a market return/dispersion trend; security performance and drawdown tables; signal classification counts; and backtest metrics from `latest_signals.csv`.

The CSVs are produced from PostgreSQL and contain no generated or mock observations. Price returns use Bhavcopy close / previous-close and are not corporate-action adjusted.
