# Tableau starter files

Actual, refreshable source files are exported to `data/processed/bi/` from PostgreSQL. `market_overview.csv` is the daily market table; `security_performance.csv` is the symbol/series comparison table; historical signals are in `data/processed/market/signals/by_equity_security/` with a compact `latest_signals.csv` for current signal distribution and strategy metrics. `MarketOverview.tds` is a Tableau data source definition, not a completed workbook.

Tableau Desktop/Reader was not detected on this machine. A Tableau workbook therefore could not be opened or verified here. After running `python -B -m src.analysis.build_bi_exports` and `python -B -m src.analysis.build_signal_history`, connect to the CSVs and use the dashboard guide in `docs/bi_dashboards.md`. Apply the charcoal palette and IBM Plex fonts where installed; Tableau may substitute fonts on systems without IBM Plex.

The prepared extracts contain actual project data. They are ignored by Git because they are regenerated from PostgreSQL and the local Milestone 7 raw archive.
