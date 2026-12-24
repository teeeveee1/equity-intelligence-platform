# Milestone 7 Acquisition Report

**Status:** Complete  
**Coverage:** 2016-12-01 through 2026-12-22  
**Report generated:** 2026-12-24

## Results

- Validated equity trading sessions: **2,483**
- Confirmed NSE market closures: **5**
- Unresolved candidate dates: **0**
- Validated ZIP/CSV pairs: **2,483**
- Legacy format sessions: **1,876**
- UDiFF format sessions: **607**
- Security rows across all sessions: **5,856,757**
- Main Board ZIP files: **2,483**
- Extracted Main Board CSV files: **2,483**
- Tracker events: **2,495**

## Confirmed Closures

- 2019-04-29
- 2019-10-21
- 2023-06-29
- 2024-01-22
- 2024-11-20

Their earlier 404 FAILED tracker events remain in the tracker; the latest event for each is NO_DATA.

## Weekend Equity Sessions Included

- 2019-10-27
- 2020-11-14
- 2023-11-12
- 2024-01-20
- 2026-11-08

## Source and Formats

Daily NSE Capital Market Bhavcopy archives were obtained from https://nsearchives.nseindia.com. The legacy CM format is used through 5 July 2024; UDiFF is used from 8 July 2024 onward. Legacy timestamp parsing accepts both four-digit and two-digit years, including the 2020-07-13 archive.

## Validation

For every successful session, the audit verified the ZIP exists and passes CRC checks, exactly one CSV member exists, the extracted CSV has the expected date and recognized format, and the SHA-256 of the extracted CSV equals the archive member's SHA-256.

The raw folder contains exactly one ZIP and one extracted CSV for every successful session. There are no partial, missing, extra, duplicate, corrupt, or date-mismatched files. All calendar candidates resolve to SUCCESS; the five closure dates resolve to NO_DATA.

## Resume

From the project root, run:
python -m src.ingestion.historical_downloader --start 2016-12-01 --end 2026-12-22

Completed dates are revalidated and skipped, failed dates are retried with the configured HTTP retry policy, requests wait one second, tracker status events are appended, and existing ZIPs and extracted CSVs are preserved. The downloader stops on an invalid existing archive or extracted CSV.

## Files

- data/raw/bhavcopy/main_board/
- data/processed/prices/download_tracker.csv
- data/reference/nse_trading_holidays.csv
- data/reference/nse_special_trading_sessions.csv
- reports/milestone7_acquisition_manifest.csv
