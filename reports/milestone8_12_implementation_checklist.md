# Milestones 8–12 Implementation Checklist

Track acceptance evidence here. Mark complete only after the indicated work passes validation.

## Milestone 8 — Data processing and quality
- [x] Inventory and parse all acquired Main Board legacy/UDiFF CSVs, plus available SME data.
- [x] Standardize deterministically with source lineage and incremental, non-destructive outputs.
- [x] Report invalid rows, duplicates, suspicious values, missing fields, and file/date coverage.
- [x] Reconcile processed output and PostgreSQL row keys against the Milestone 7 manifest. Twelve pre-existing sample rows with null series were preserved, linked to missing-series issues, and filtered from analytics; all standardized keys and shared values match.

## Milestone 9 — Analytical engine
- [x] Implement returns, SMA/EMA, RSI, MACD, volatility, trend, volume, drawdown, risk, and comparisons.
- [x] Define safe warm-up/missing-data behavior and queryable date/security outputs.
- [x] Add mathematical correctness tests.

## Milestone 10 — Explainable signals and backtesting
- [x] Implement transparent Buy/Sell/Hold rules with component-level reasons and invalidation conditions.
- [x] Implement cost/slippage-aware backtesting with next-session execution and no look-ahead.
- [x] Test signal and backtest metrics independently.
- [x] Generate and reconcile historical signal records against the loaded database (7,560 equity symbol/series histories; 5,307,460 indicator records; 7,560 latest signals).

## Milestone 11 — Interactive and BI dashboards
- [x] Build a Plotly application with search, ranges, charts, risk, signals, comparisons, and backtests.
- [x] Smoke test the application against the fully loaded PostgreSQL dataset (RELIANCE/TCS, 733 selected observations; latest date 2026-12-22; two-security backtest payload returned).
- [x] Prepare Power BI theme, Power Query and real-data exports (2,483 market overview dates; 7,560 security performance rows); native dashboard awaits Power BI Desktop validation.
- [x] Prepare Tableau data source and documentation; native workbook validation awaits Tableau Desktop/Reader, which is not installed on this machine.
- [x] Apply the charcoal/cream IBM Plex design system in the Plotly application and Power BI theme; Tableau source remains a data source definition.

## Milestone 12 — Reproducibility and handoff
- [x] Add deterministic unit and mocked API tests, runtime error handling, setup and database documentation.
- [x] Update final report and README with the completed database/export evidence.
- [x] Verify generated datasets and app payloads use actual acquired data; report native BI authoring/validation as an external action.

## Evidence log
- Started: 2026-12-24
- Milestone 7 raw archive/CSV pairs: 2,483 / 2,483 per the existing audit report.
- Final execution state: Milestones 8–10 and the Plotly portion of Milestone 11 are complete. Native Power BI/Tableau workbooks remain blocked on their desktop applications.
- 2026-12-24 update: standardization processed 2,483 manifest dates and 1 SME input into 2,484 lineage-tracked outputs (5,842,989 accepted rows). It recorded 14,235 rejected rows and 222 review-only anomalies. PostgreSQL loading and read-only key/value reconciliation completed; details are in the final report.
- 2026-12-24 update: 15 automated tests passed, including legacy two-digit date parsing, Wilder RSI seed, signal warm-up, next-session single-security and equal-weight portfolio execution, and API payload ranges.
- 2026-12-24 update: live Plotly data payload tested against PostgreSQL using RELIANCE and TCS; 733 selected observations through 2026-12-22 and a two-security portfolio payload returned.
- 2026-12-24 update: PostgreSQL load complete: 5,842,989 standardized rows read; 5,836,008 inserted; 6,981 existing conflicts skipped. Read-only reconciliation found 12 pre-existing database rows with null series (two dates), all linked to missing-series QC records; all standardized keys and shared values match.
- 2026-12-24 update: historical signal build complete for 7,560 equity symbol/series combinations and 5,307,460 history records. Latest signal summaries generated for all 7,560 combinations.
- 2026-12-24 update: BI exports generated from PostgreSQL: 2,483 market overview rows and 7,560 security performance rows. Automated suite passed: 15 tests.
- External completion item: Power BI Desktop and Tableau Desktop/Reader are absent, so native workbook creation, refresh, and visual validation cannot be performed here. Power BI theme/Power Query and Tableau TDS source are prepared.
