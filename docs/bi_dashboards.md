# Power BI and Tableau data guide

## Shared prepared data

After the database loader succeeds, run:

```powershell
python -B -m src.analysis.build_signal_history
python -B -m src.analysis.build_bi_exports
```

`data/processed/bi/market_overview.csv` contains actual daily counts, turnover, equal-weight close/previous-close return, cross-sectional return dispersion, and advancing/declining/unchanged counts. `security_performance.csv` contains first/last close, period return, annualized volatility, maximum drawdown, turnover and volume by symbol and series. `data/processed/market/signals/latest_signals.csv` adds actual latest signal explanations and single-security SMA50 strategy metrics; `signals/by_equity_security/` holds date-by-date signal and indicator records for the six project equity series.

These outputs are local derived datasets and are ignored by Git. Regenerate them after reloading PostgreSQL. The Power BI and Tableau desktop applications were not detected on the build machine, so their native dashboard files could not be opened or validated here.

## Power BI

Use `powerbi/MarketOverview.pq` and replace its root folder with the local project path. Import `powerbi/EquityIntelligenceTheme.json`. Load the daily, security, and latest-signal CSVs as separate tables. Put trade date and symbol/series in slicers. Useful views include daily turnover/return, advancers versus decliners, a security return/volatility/drawdown table, signal counts and strategy return versus buy-and-hold. Signal history can be loaded from the per-security folder when detailed history is needed.

## Tableau

Open `tableau/MarketOverview.tds` after generating `market_overview.csv`, then connect to `security_performance.csv` for security comparisons. Add date, symbol and series filters. Use the historical signal folder for technical indicators and signal classification; use `latest_signals.csv` for current signal distribution and backtest statistics. Use IBM Plex Sans for labels and IBM Plex Serif for section headings when those font families are installed in Tableau's host system.

No desktop workbook is labelled complete until it has been opened and refreshed in its respective application. Power BI Desktop and Tableau Desktop/Reader installation and any required license remain the user's local setup step.
