# Corporate-action-adjusted price layer

## Scope and status

`data/reference/corporate_actions.csv` is the reviewed event ledger. `src/cleaning/adjust_corporate_actions.py` is a deterministic, non-destructive transformation layer. It adds adjusted price columns beside the source columns and does not write to raw Bhavcopy files, source DataFrames, or PostgreSQL. The Plotly application, technical indicators, historical signal builder, and BI export builder now pass data through this layer before price-based analytics. PostgreSQL and NSE Bhavcopy values remain raw.

Only the four confirmed events in the ledger are adjusted. Event terms and dates are marked `CONFIRMED`; the factor methodology and its source basis are separately identified in `factor_status`, `factor_method`, and `notes`.

## Verified events

| Event | Relevant dates | Entitlement | Price factor applied to pre-ex-date rows |
|---|---|---:|---:|
| RELIANCE bonus | Ex-date 2017-09-07; record date 2017-09-09 | 1 new share for 1 old share | 0.5 |
| TCS bonus | Ex-date 2018-05-31; record date 2018-06-02 | 1 new share for 1 old share | 0.5 |
| RELIANCE/Jio Financial demerger | Appointed date: close of 2023-03-31; scheme effective: 2023-07-01; ex/record date: 2023-07-20; Jio Financial listing: 2023-08-21 | 1 Jio Financial share for 1 RELIANCE share | 2580 / 2841.85 = 0.9078593169942115 |
| RELIANCE bonus | Ex/effective/record date 2024-10-28 | 1 new share for 1 old share | 0.5 |

The demerger's price inputs are confirmed by the NSE Main Board Bhavcopy records: RELIANCE closed at 2841.85 on 2023-07-19 and its discovered post-demerger price was 2580.00 in the special pre-open session on 2023-07-20 (`cm19JUL2023bhav.csv`, `cm20JUL2023bhav.csv`). The derived Jio Financial value was 261.85 per parent share (2841.85 - 2580.00). The RIL annual report confirms the appointed and scheme-effective dates, 1:1 allotment entitlement, record date, and 2023-08-21 listing. NSE circular NSE/CMTR/57524 confirms the special pre-open session and ex-date. RIL's separate 95.32%/4.68% tax cost apportionment is not used as a market-price adjustment factor.

Primary references are stored in each ledger row. They include the RIL annual reports/filings, the NSE TCS and RELIANCE corporate-action circulars, TCS's notice, and the exchange corporate-action record for the 2017 RELIANCE bonus.

## Formulas and transformation behavior

For a bonus of `new_shares` for each `old_shares`, the factor applied to pre-ex-date per-share OHLC is:

```text
old_shares / (old_shares + new_shares)
```

For both 1:1 bonuses this is `1 / (1 + 1) = 0.5`.

For the Jio Financial spin-off, the multiplicative parent-price factor is:

```text
NSE-discovered ex-demerger RELIANCE price / prior cum-demerger RELIANCE close
= 2580.00 / 2841.85
= 0.9078593169942115
```

For each raw row, all verified event factors with `ex_date > trade_date` are multiplied together and applied to `open`, `high`, `low`, and `close`. On the ex-date, the current day's OHLC is already on the post-action basis, so that event factor is excluded from those columns. `previous_close` is a reference to the prior session's price; its factor includes events where `ex_date >= trade_date`. This makes `adjusted_previous_close` on the ex-date equal the prior row's `adjusted_close`, before ordinary market movement on the ex-date.

All raw columns remain in the returned frame unchanged. Added fields are `price_adjustment_factor`, `previous_close_adjustment_factor`, `adjusted_open`, `adjusted_high`, `adjusted_low`, `adjusted_close`, `adjusted_previous_close` (when raw `previous_close` exists), action IDs, and an adjustment-version marker. The analytics layer uses adjusted OHLC and adjusted previous close for price returns, indicators, indexed comparisons, and price-based performance; it retains `raw_*` columns in transformed frames and API/signal outputs where those values are exposed. Volume and turnover remain raw. Positive multiplicative factors preserve OHLC ordering; invalid raw OHLC is rejected rather than silently repaired.

Example:

```python
import pandas as pd
from src.cleaning.adjust_corporate_actions import adjust_prices

raw = pd.read_csv("data/processed/market/by_source/example.standardized.csv")
adjusted = adjust_prices(raw)
```

The transformation is repeatable: it always derives adjusted values from the unchanged raw columns, so passing a prior output back through the function produces the same adjusted columns. It does not persist or overwrite either input or output files.

## Assumptions and limitations

- The demerger factor is a multiplicative **price-continuity convention** using the verified NSE special-pre-open discovered parent price. It is not the RIL tax acquisition-cost apportionment and does not reconstruct the value or daily return path of Jio Financial before its listing.
- The 1:1 bonus factors use the standard old-share/new-share price scaling assumption. They adjust historical per-share OHLC; they do not model investor holdings or cash flows.
- No total-return series is produced. Cash dividends, including ordinary and special dividends, are unsupported.
- Rights issues are unsupported. In particular, RELIANCE's 2020 1:15 rights issue at ₹1,257 per share is not represented; rights entitlement, subscription price, take-up, and theoretical ex-rights adjustment require separate treatment.
- Other mergers, demergers, splits, consolidations, bonus issues, symbol changes, and capital reorganizations are unsupported unless separately verified and added to the ledger.
- The factor is applied to equity rows for the affected symbol and source segment, and to the supported project equity series when a `series` column is present. Non-equity series and other segments are left at factor 1. Callers without those scope columns must provide an equity-only frame.
- Analytics apply only the four verified ledger events. No total-return series is produced; cash dividends and rights issues remain unsupported.
- Portfolio strategy construction and KPI naming are separate concerns. This integration supplies adjusted prices to existing analytics but does not alter portfolio-universe selection, execution assumptions, or KPI labels.
