"""Export compact, real-data BI tables from the existing PostgreSQL schema."""
from pathlib import Path
import json

import pandas as pd
from sqlalchemy import text

from database.connect_db import engine

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/processed/bi"

MARKET_SQL = text("""
WITH preferred AS (
  SELECT trade_date, symbol, series, close, previous_close, volume, turnover,
         ROW_NUMBER() OVER (PARTITION BY trade_date, symbol ORDER BY (series='EQ') DESC, series) AS rn
  FROM daily_prices WHERE source_segment='MAIN_BOARD' AND symbol IS NOT NULL AND BTRIM(symbol)<>'' AND series IN ('EQ','BE','BZ','SM','ST','SZ')
    AND open >= 0 AND high >= GREATEST(open, low, close) AND low <= LEAST(open, high, close)
    AND close >= 0 AND volume >= 0 AND turnover >= 0
), daily AS (
  SELECT trade_date, symbol, close, previous_close, volume, turnover,
         CASE WHEN previous_close > 0 THEN close / previous_close - 1 END AS daily_return
  FROM preferred WHERE rn=1
)
SELECT trade_date, COUNT(*) AS security_count, SUM(volume) AS total_volume,
       SUM(turnover) AS total_turnover, AVG(daily_return) AS equal_weight_return,
       STDDEV_SAMP(daily_return) AS cross_section_return_dispersion,
       COUNT(*) FILTER (WHERE daily_return > 0) AS advancers,
       COUNT(*) FILTER (WHERE daily_return < 0) AS decliners,
       COUNT(*) FILTER (WHERE daily_return = 0) AS unchanged
FROM daily GROUP BY trade_date ORDER BY trade_date
""")

SECURITY_SQL = text("""
WITH daily AS (
  SELECT trade_date, symbol, series, close, previous_close, volume, turnover,
         CASE WHEN previous_close > 0 THEN close / previous_close - 1 END AS ret,
         MAX(close) OVER (PARTITION BY symbol, series ORDER BY trade_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS peak
  FROM daily_prices WHERE source_segment='MAIN_BOARD' AND symbol IS NOT NULL AND BTRIM(symbol)<>'' AND series IN ('EQ','BE','BZ','SM','ST','SZ')
    AND open >= 0 AND high >= GREATEST(open, low, close) AND low <= LEAST(open, high, close)
    AND close >= 0 AND volume >= 0 AND turnover >= 0
), ranked AS (
  SELECT *, FIRST_VALUE(close) OVER (PARTITION BY symbol, series ORDER BY trade_date) AS first_close,
         FIRST_VALUE(close) OVER (PARTITION BY symbol, series ORDER BY trade_date DESC) AS last_close
  FROM daily
)
SELECT symbol, series, MIN(trade_date) AS first_trade_date, MAX(trade_date) AS last_trade_date,
       COUNT(*) AS sessions, MIN(first_close) AS first_close, MIN(last_close) AS last_close,
       MIN(last_close) / NULLIF(MIN(first_close),0) - 1 AS period_return,
       STDDEV_SAMP(ret) * SQRT(252) AS annualized_volatility,
       MIN(close / NULLIF(peak,0) - 1) AS max_drawdown,
       SUM(volume) AS total_volume, SUM(turnover) AS total_turnover
FROM ranked GROUP BY symbol, series ORDER BY symbol, series
""")


def build() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    with engine.connect() as connection:
        count, first_date, last_date = connection.execute(text("SELECT COUNT(*), MIN(trade_date), MAX(trade_date) FROM daily_prices")).one()
        market = pd.read_sql_query(MARKET_SQL, connection)
        securities = pd.read_sql_query(SECURITY_SQL, connection)
    market.to_csv(OUT / "market_overview.csv", index=False, date_format="%Y-%m-%d")
    securities.to_csv(OUT / "security_performance.csv", index=False, date_format="%Y-%m-%d")
    report = {"database_table":"public.daily_prices", "database_rows":int(count), "first_date":str(first_date), "last_date":str(last_date), "market_overview_rows":len(market), "security_performance_rows":len(securities), "source_segment":"MAIN_BOARD", "series_preference":"EQ then lexical series, one symbol per day", "price_return_basis":"NSE close / previous_close - 1; not adjusted for corporate actions", "files":["market_overview.csv","security_performance.csv"]}
    (OUT / "export_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)
    return report


if __name__ == "__main__":
    build()
    engine.dispose()
