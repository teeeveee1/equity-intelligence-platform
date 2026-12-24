
# Equity Intelligence Platform

An explainable financial analytics platform for the Indian stock market (NSE).

## Project Overview

The platform analyses historical stock market data to generate explainable trading signals, evaluate investment risk, and test trading strategies against historical market performance.

## Project Scope

- Market: National Stock Exchange of India (NSE)
- Coverage: NSE-listed equities
- Historical period: 1 December 2016 to 22 December 2026
- Data frequency: Daily

## Technology Stack

- Python
- PostgreSQL
- Pandas
- Plotly
- Power BI
- Tableau

## Core Features

- Historical market data collection
- Data cleaning and validation
- Exploratory data analysis
- Technical indicators
- Explainable Buy / Sell / Hold signals
- Risk analysis
- Strategy backtesting
- Interactive dashboards

## Project Status

- Milestone 7: Historical NSE Equity Data Acquisition - Completed

## Milestones 8-12: Analytics and Applications

- Milestone 8: Legacy/UDiFF standardisation and row-level quality reporting - Complete; PostgreSQL key/value reconciliation is complete with 12 pre-existing invalid sample rows retained and documented.
- Milestone 9: Technical indicators and risk calculations - Implemented and unit tested.
- Milestone 10: Explainable signals and cost-aware backtesting - Implemented and unit tested; historical signal exports are generated from PostgreSQL.
- Milestone 11: Interactive Plotly research terminal - Complete. Native Power BI/Tableau dashboard authoring and validation remain outstanding; source/theme assets are prepared, but the required desktop applications were not detected on the build machine.
- Milestone 12: Reproducibility and handoff documentation - Complete; see `docs/architecture_milestones8_12.md`, the persistent checklist and final report.

### Milestone 8-12 commands

```powershell
python -B -m src.cleaning.milestone8_pipeline
python -B -m database.load_milestone8_prices
python -B -m src.analysis.build_signal_history
python -B -m src.analysis.build_bi_exports
python -B -m src.app.server
```

The historical processed data under `data/processed/market/` is generated incrementally from the Milestone 7 raw files and is not tracked by Git. The loader uses the existing PostgreSQL `daily_prices` table and conflict key; it does not change the schema. The local Plotly app listens at `http://127.0.0.1:8050` and reads actual records from PostgreSQL.

See [architecture and formulas](docs/architecture_milestones8_12.md), [BI data and desktop setup](docs/bi_dashboards.md), and [the Milestone 8-12 final report](reports/milestone8_12_final_report.md) for validation results, known limits and handoff details.

- Milestone 1: Project Foundation — Completed
- Milestone 2: NSE Security Master Acquisition — Completed
- Milestone 3: Data Cleaning & Validation — Completed
- Milestone 4: PostgreSQL Database Engineering - Completed (existing schema and idempotent loader reused; Milestones 8-12 add no schema changes)

## Data Quality & Validation


### Security Master Overview

| Market Segment | Records |
|---|---:|
| Main Board | 2,651 |
| SME | 584 |
| Total | 3,235 |

### Data Cleaning

- Standardized column names.
- Removed completely empty columns.
- Aligned Main Board and SME dataset structures.
- Combined both datasets into a unified security master.
- Converted listing dates into a consistent datetime format.
- Preserved unavailable SME MARKET_LOT values as missing.

### Data Validation

- Checked duplicate symbols and ISIN numbers.
- Checked missing values.
- Validated ISIN formats.
- Checked listing dates and future dates.
- Verified market segment distribution.

### Automated Testing

- Implemented six automated tests using pytest.
- All six tests passed.

### Data Limitations

- The security master represents a current snapshot, not a complete historical record.
- Historical and delisted securities may not be represented.
- SME MARKET_LOT information was unavailable in the source file.


## Milestone 5: Exploratory Data Analysis and Visualisation

### Overview

Performed exploratory data analysis on the consolidated NSE security master dataset using Python, Pandas and Plotly.

### Analysis Performed

- Analysed security distribution across Main Board and SME segments.
- Examined trading series distribution.
- Analysed listing-year distribution.
- Identified missing values and data quality issues.
- Checked uniqueness of security symbols and ISINs.
- Examined the listing date range.

### Key Findings

| Metric | Result |
|---|---:|
| Total securities | 3,235 |
| Main Board securities | 2,651 |
| SME securities | 584 |
| Unique symbols | 3,235 |
| Unique ISINs | 3,235 |
| Listing date range | 1995–2026 |

### Visualisation

Created a consolidated interactive Plotly dashboard containing:

- KPI summary cards.
- Securities by listing year.
- Market segment distribution.
- Trading series distribution.
- Data quality summary.
- Key observations.

### Output Files

- `data/processed/security_master_eda.csv`
- `reports/security_master_dashboard.html`

### Tools Used

Python, Pandas, Plotly, PostgreSQL.


## Milestone 6: Historical Price Data Pipeline

### Overview

Developed a standardisation and ingestion pipeline for NSE historical Bhavcopy data, supporting multiple source formats and market segments.

### Data Sources and Format Support

- Legacy NSE CM Bhavcopy CSV format.
- Newer NSE CM UDiFF Bhavcopy format.
- NSE SME Bhavcopy CSV format.

### Data Standardisation

- Column mapping and standardisation.
- Trade date parsing.
- Numeric type conversion.
- Symbol, ISIN and series normalisation.
- OHLC validation.
- Missing-value inspection.
- Duplicate-key detection.

### Database Integration

Historical price records are stored in PostgreSQL in the `daily_prices` table.

The Python loader uses SQLAlchemy and supports:

- Batch insertion of 500 records.
- Missing-value handling.
- Duplicate prevention through a composite unique index.
- Safe repeated execution using `ON CONFLICT DO NOTHING`.

### Original Starter-Sample Validation (Before Milestone 7)

| Metric | Result |
|---|---:|
| Standardised records | 6,993 |
| Main Board records | 6,526 |
| SME records | 467 |
| Unique symbols | 4,128 |
| Trading dates represented | 2 |
| Invalid OHLC records | 0 |
| Missing trade dates | 0 |
| Duplicate records skipped on reload | 6,993 |

The following figures describe the small initial validation sample, not the completed historical dataset:

### Initial Sample Coverage

The validation dataset contains:

- 5 July 2024: Legacy Main Board Bhavcopy.
- 8 December 2026: UDiFF Main Board Bhavcopy.
- 8 December 2026: SME Bhavcopy.

The ingestion pipeline was subsequently used to complete the historical acquisition described in Milestone 7 below.

### Output

- `data/processed/prices/standardized_daily_prices.csv`
- PostgreSQL table: `public.daily_prices`


## Milestone 7: Historical NSE Equity Data Acquisition

### Completion Summary

Acquired and validated NSE daily cash-equity Bhavcopy data from 1 December 2016 through 22 December 2026.

| Measure | Result |
|---|---:|
| Trading sessions acquired | 2,483 |
| Confirmed exchange closures | 5 |
| Unresolved candidate dates | 0 |
| Validated Main Board ZIP/CSV pairs | 2,483 |
| Legacy-format sessions | 1,876 |
| UDiFF-format sessions | 607 |
| Total security rows | 5,856,757 |

The session count includes five weekend equity sessions: four Diwali Muhurat sessions and the 20 January 2024 special live session. The five confirmed closures are retained as `NO_DATA` tracker events, with their earlier 404 failure events preserved in tracker history.

### Source and Formats

- Source: NSE official historical CM Bhavcopy archives at `nsearchives.nseindia.com`.
- Legacy CSV format: through 5 July 2024, including legacy timestamps with either two-digit or four-digit years.
- UDiFF CSV format: from 8 July 2024 onward.
- Raw ZIP archives and extracted CSV files are stored under `data/raw/bhavcopy/main_board`.
- Exchange holidays are listed in `data/reference/nse_trading_holidays.csv`; weekend equity sessions are listed in `data/reference/nse_special_trading_sessions.csv`.

### Validation

Every successful ZIP passed CRC validation and contained exactly one Bhavcopy CSV. Each extracted CSV was checked against its expected trade date and compared byte-for-byte with the archive member using SHA-256. The final reconciliation found no missing, duplicate, corrupt, mismatched, or untracked raw files and no unresolved candidate dates.

### Resume Instructions

Run the downloader for the desired range. Completed dates are revalidated and skipped, failed dates are retried, and tracker status events are appended so prior outcomes remain auditable:

```powershell
python -m src.ingestion.historical_downloader --start 2016-12-01 --end 2026-12-22
```

The downloader processes dates sequentially, waits one second before each request, retries transient HTTP/network failures, preserves existing ZIPs and extracted CSVs, and stops if an existing archive or CSV fails integrity validation.

### Acquisition Artifacts

- `reports/milestone7_acquisition_report.md`
- `reports/milestone7_acquisition_manifest.csv`
- `data/processed/prices/download_tracker.csv`

## Milestones 8–12: Analysis and Application

Milestones 8–10 and the Plotly application portion of Milestone 11 are implemented and validated against the acquired NSE dataset. The pipeline standardized 5,842,989 rows from 2,484 source CSVs (2,483 Main Board sessions plus the available SME sample). It reported 14,235 invalid or duplicate rows for review, retained 222 suspicious-price observations with review flags, and did not fabricate optional missing fields.

The existing PostgreSQL `public.daily_prices` schema was retained. The idempotent load read 5,842,989 standardized rows, inserted 5,836,008 and skipped 6,981 conflicts. Read-only reconciliation found 12 pre-existing database sample rows with null series, all linked to missing-series quality records; every standardized key and every shared value matched. Analytics filter those invalid sample rows.

The explainable technical engine generated indicator and signal history for 7,560 equity symbol/series combinations (5,307,460 history records) and latest signal summaries for all 7,560. The Plotly application supports search, date ranges, technical charts, signal explanations, comparisons and cost-aware backtests. Launch it with:

```powershell
python -m src.app.server
```

BI exports are written to `data/processed/bi/market_overview.csv` (2,483 daily rows) and `data/processed/bi/security_performance.csv` (7,560 rows). Power BI theme and Power Query assets are under `powerbi/`; Tableau's TDS source is under `tableau/`. Power BI Desktop and Tableau Desktop/Reader are not installed, so native workbook creation, refresh and visual validation remain outstanding. No `.pbix`, `.pbip` or `.twb` dashboard is claimed.

Run the automated verification suite with:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests
```

The completed implementation report and tracked acceptance evidence are in `reports/milestone8_12_final_report.md` and `reports/milestone8_12_implementation_checklist.md`.
