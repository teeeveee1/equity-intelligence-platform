"""Export compact BI tables using the reviewed adjusted-price transform."""
from pathlib import Path
import json

import numpy as np
import pandas as pd
from sqlalchemy import text

from database.connect_db import engine
from src.cleaning.adjust_corporate_actions import ADJUSTMENT_VERSION, adjust_prices

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/processed/bi"
BI_CALCULATION_VERSION = "bi-adjusted-prices-v2"

MARKET_SQL = text("""
WITH preferred AS (
  SELECT trade_date, symbol, series, open, high, low, close, previous_close, volume, turnover,
         ROW_NUMBER() OVER (PARTITION BY trade_date, symbol ORDER BY (series='EQ') DESC, series) AS rn
  FROM daily_prices WHERE source_segment='MAIN_BOARD' AND symbol IS NOT NULL AND BTRIM(symbol)<>'' AND series IN ('EQ','BE','BZ','SM','ST','SZ')
    AND open >= 0 AND high >= GREATEST(open, low, close) AND low <= LEAST(open, high, close)
    AND close >= 0 AND volume >= 0 AND turnover >= 0
)
SELECT trade_date, symbol, series, open, high, low, close, previous_close, volume, turnover
FROM preferred WHERE rn=1 ORDER BY trade_date, symbol
""")

VALID_ROWS = """source_segment='MAIN_BOARD' AND symbol IS NOT NULL AND BTRIM(symbol)<>'' AND series IN ('EQ','BE','BZ','SM','ST','SZ')
    AND open >= 0 AND high >= GREATEST(open, low, close) AND low <= LEAST(open, high, close)
    AND close >= 0 AND volume >= 0 AND turnover >= 0"""

SECURITY_SQL = text(f"""SELECT trade_date, symbol, series, open, high, low, close, previous_close, volume, turnover
FROM daily_prices WHERE {VALID_ROWS} ORDER BY symbol, series, trade_date""")


def _add_return_stats(state: dict, returns: pd.Series) -> None:
    valid = returns.dropna().to_numpy(dtype=float)
    state["return_count"] += int(valid.size)
    state["return_sum"] += float(valid.sum())
    state["return_sumsq"] += float(np.square(valid).sum())


def _sample_std(count: int, total: float, total_sq: float) -> float | None:
    if count < 2:
        return None
    return float(np.sqrt(max(0.0, (total_sq - total * total / count) / (count - 1))))


def _update_security_states(states: dict, frame: pd.DataFrame) -> None:
    for key, group in frame.groupby(["symbol", "series"], sort=False):
        group = group.sort_values("trade_date", kind="stable")
        state = states.setdefault(key, {"first_trade_date": None, "last_trade_date": None,
            "sessions": 0, "first_close": None, "last_close": None,
            "first_adjusted_close": None, "last_adjusted_close": None, "peak": -np.inf,
            "max_drawdown": 0.0, "return_count": 0, "return_sum": 0.0, "return_sumsq": 0.0,
            "total_volume": 0, "total_turnover": 0.0})
        closes = group["adjusted_close"].to_numpy(dtype=float)
        peaks = np.maximum.accumulate(np.maximum(state["peak"], closes))
        drawdowns = closes / peaks - 1
        if len(group):
            state["first_trade_date"] = state["first_trade_date"] or group["trade_date"].iloc[0]
            state["last_trade_date"] = group["trade_date"].iloc[-1]
            raw_closes = group["close"].to_numpy(dtype=float)
            state["first_close"] = state["first_close"] if state["first_close"] is not None else float(raw_closes[0])
            state["last_close"] = float(raw_closes[-1])
            state["first_adjusted_close"] = state["first_adjusted_close"] if state["first_adjusted_close"] is not None else float(closes[0])
            state["last_adjusted_close"] = float(closes[-1])
            state["peak"] = float(peaks[-1])
            state["max_drawdown"] = min(state["max_drawdown"], float(drawdowns.min()))
            state["sessions"] += len(group)
            state["total_volume"] += int(group["volume"].sum())
            state["total_turnover"] += float(group["turnover"].sum())
            if "adjusted_previous_close" in group:
                prev = group["adjusted_previous_close"]
                returns = group["adjusted_close"].div(prev.where(prev > 0)).sub(1)
                _add_return_stats(state, returns)


def _finish_security_states(states: dict) -> pd.DataFrame:
    rows = []
    for (symbol, series), state in states.items():
        rows.append({"symbol": symbol, "series": series,
            "first_trade_date": state["first_trade_date"], "last_trade_date": state["last_trade_date"],
            "sessions": state["sessions"], "first_close": state["first_close"], "last_close": state["last_close"],
            "first_raw_close": state["first_close"], "last_raw_close": state["last_close"],
            "first_adjusted_close": state["first_adjusted_close"], "last_adjusted_close": state["last_adjusted_close"],
            "period_return": state["last_adjusted_close"] / state["first_adjusted_close"] - 1 if state["first_adjusted_close"] else None,
            "annualized_volatility": (_sample_std(state["return_count"], state["return_sum"], state["return_sumsq"]) * np.sqrt(252)
                                      if state["return_count"] >= 2 else None),
            "max_drawdown": state["max_drawdown"], "total_volume": state["total_volume"],
            "total_turnover": state["total_turnover"]})
    return pd.DataFrame(rows).sort_values(["symbol", "series"]).reset_index(drop=True)


def _update_market_states(states: dict, frame: pd.DataFrame) -> None:
    work = frame.copy()
    work["daily_return"] = work["adjusted_close"].div(
        work["adjusted_previous_close"].where(work["adjusted_previous_close"] > 0)
    ).sub(1)
    for trade_date, group in work.groupby("trade_date", sort=False):
        state = states.setdefault(pd.Timestamp(trade_date), {"security_count": 0, "total_volume": 0,
            "total_turnover": 0.0, "return_count": 0, "return_sum": 0.0, "return_sumsq": 0.0,
            "advancers": 0, "decliners": 0, "unchanged": 0})
        returns = group["daily_return"].dropna()
        state["security_count"] += len(group)
        state["total_volume"] += int(group["volume"].sum())
        state["total_turnover"] += float(group["turnover"].sum())
        _add_return_stats(state, returns)
        state["advancers"] += int(returns.gt(0).sum())
        state["decliners"] += int(returns.lt(0).sum())
        state["unchanged"] += int(returns.eq(0).sum())


def _finish_market_states(states: dict) -> pd.DataFrame:
    rows = []
    for trade_date, state in sorted(states.items()):
        rows.append({"trade_date": trade_date, "security_count": state["security_count"],
            "total_volume": state["total_volume"], "total_turnover": state["total_turnover"],
            "equal_weight_return": state["return_sum"] / state["return_count"] if state["return_count"] else None,
            "cross_section_return_dispersion": _sample_std(state["return_count"], state["return_sum"], state["return_sumsq"]),
            "advancers": state["advancers"], "decliners": state["decliners"], "unchanged": state["unchanged"]})
    return pd.DataFrame(rows)


def build() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    market_states, security_states = {}, {}
    with engine.connect() as raw_connection:
        connection = raw_connection.execution_options(stream_results=True)
        count, first_date, last_date = connection.execute(text("SELECT COUNT(*), MIN(trade_date), MAX(trade_date) FROM daily_prices")).one()
        for chunk in pd.read_sql_query(MARKET_SQL, connection, chunksize=100_000, parse_dates=["trade_date"]):
            adjusted = adjust_prices(chunk)
            _update_market_states(market_states, adjusted)
        for chunk in pd.read_sql_query(SECURITY_SQL, connection, chunksize=100_000, parse_dates=["trade_date"]):
            adjusted = adjust_prices(chunk)
            _update_security_states(security_states, adjusted)
    market = _finish_market_states(market_states)
    securities = _finish_security_states(security_states)
    market.to_csv(OUT / "market_overview.csv", index=False, date_format="%Y-%m-%d")
    securities.to_csv(OUT / "security_performance.csv", index=False, date_format="%Y-%m-%d")
    report = {"database_table":"public.daily_prices", "database_rows":int(count), "first_date":str(first_date), "last_date":str(last_date), "market_overview_rows":len(market), "security_performance_rows":len(securities), "source_segment":"MAIN_BOARD", "series_preference":"EQ then lexical series, one symbol per day", "price_return_basis":"corporate-action-adjusted close / adjusted previous close - 1", "corporate_action_adjustment_version":ADJUSTMENT_VERSION, "bi_calculation_version":BI_CALCULATION_VERSION, "total_return_accuracy":False, "unsupported_actions":["dividends","rights issues"], "files":["market_overview.csv","security_performance.csv"]}
    (OUT / "export_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)
    return report


if __name__ == "__main__":
    build()
    engine.dispose()
