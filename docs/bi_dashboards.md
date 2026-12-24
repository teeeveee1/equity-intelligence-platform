# Power BI and Tableau data guide

## Shared prepared data

After the database loader succeeds, run:

```powershell
python -B -m src.analysis.build_signal_history
python -B -m src.analysis.build_bi_exports
```

`data/processed/bi/market_overview.csv` contains actual daily counts, turnover, equal-weight adjusted close/adjusted previous-close return, cross-sectional return dispersion, and advancing/declining/unchanged counts. `security_performance.csv` retains raw first/last close fields and adds explicitly named adjusted first/last close fields; price return, annualized volatility, and maximum drawdown use adjusted prices. `data/processed/market/signals/latest_signals.csv` adds signal explanations and single-security SMA50 strategy metrics computed from adjusted prices; per-security signal history retains raw and adjusted close fields.

The builders apply the reviewed ledger in `data/reference/corporate_actions.csv` before price-based calculations. PostgreSQL and raw NSE files remain unchanged. These are adjusted price returns, not total returns: dividends and rights issues are unsupported. Rerun both commands above to regenerate derived CSVs after this integration.

These outputs are local derived datasets and are ignored by Git. Regenerate them after reloading PostgreSQL. The Power BI and Tableau desktop applications were not detected on the build machine, so their native dashboard files could not be opened or validated here.

## Power BI

Use `powerbi/MarketOverview.pq` and replace its root folder with the local project path. Import `powerbi/EquityIntelligenceTheme.json`. Load the daily, security, and latest-signal CSVs as separate tables. Put trade date and symbol/series in slicers. Useful views include daily turnover/return, advancers versus decliners, a security return/volatility/drawdown table, signal counts and strategy return versus buy-and-hold. Signal history can be loaded from the per-security folder when detailed history is needed.

## Tableau

Open `tableau/MarketOverview.tds` after generating `market_overview.csv`, then connect to `security_performance.csv` for security comparisons. Add date, symbol and series filters. Use the historical signal folder for technical indicators and signal classification; use `latest_signals.csv` for current signal distribution and backtest statistics. Use IBM Plex Sans for labels and IBM Plex Serif for section headings when those font families are installed in Tableau's host system.

No desktop workbook is labelled complete until it has been opened and refreshed in its respective application. Power BI Desktop and Tableau Desktop/Reader installation and any required license remain the user's local setup step.
