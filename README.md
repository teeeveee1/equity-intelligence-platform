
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
