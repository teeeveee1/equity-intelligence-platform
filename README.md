
# Equity Intelligence Platform

An explainable financial analytics platform for the Indian stock market (NSE).

## Project Overview

The platform analyses historical stock market data to generate explainable trading signals, evaluate investment risk, and test trading strategies against historical market performance.

## Project Scope

- Market: National Stock Exchange of India (NSE)
- Coverage: NSE-listed equities
- Historical period: December 2016 – December 2026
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

- Milestone 1: Project Foundation — Completed
- Milestone 2: NSE Security Master Acquisition — Completed
- Milestone 3: Data Cleaning & Validation — Completed
- Milestone 4: PostgreSQL Database Engineering — Not Started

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

### Validation Results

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

### Current Data Coverage

The validation dataset contains:

- 5 July 2024: Legacy Main Board Bhavcopy.
- 8 December 2026: UDiFF Main Board Bhavcopy.
- 8 December 2026: SME Bhavcopy.

**Note:** The ingestion pipeline has been implemented and tested using sample files. Full historical acquisition across the intended ten-year period remains pending.

### Output

- `data/processed/prices/standardized_daily_prices.csv`
- PostgreSQL table: `public.daily_prices`
