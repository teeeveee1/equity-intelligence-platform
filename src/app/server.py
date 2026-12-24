"""Small local HTTP/Plotly application backed by the project's PostgreSQL table."""
from __future__ import annotations

from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import pandas as pd
from sqlalchemy import URL, create_engine, text
from dotenv import load_dotenv
import os

from src.cleaning.adjust_corporate_actions import adjust_prices
from src.analysis.technical_engine import backtest, explain_signal, indicators

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
DB_URL = URL.create("postgresql+psycopg", username=os.getenv("DB_USER"),
                    password=os.getenv("DB_PASSWORD"), host=os.getenv("DB_HOST"),
                    port=int(os.getenv("DB_PORT", "5432")), database=os.getenv("DB_NAME"))
ENGINE = create_engine(DB_URL, pool_pre_ping=True)
ASSETS = Path(__file__).with_name("static")


def query_series(symbol: str, start: str, end: str) -> pd.DataFrame:
    start_date = pd.Timestamp(start) - pd.Timedelta(days=365)
    query = text("""
        SELECT trade_date, symbol, series, open, high, low, close, previous_close,
               volume, turnover
        FROM daily_prices
        WHERE symbol = :symbol AND source_segment = 'MAIN_BOARD'
          AND trade_date >= :start_date AND trade_date <= :end_date
          AND symbol IS NOT NULL AND series IN ('EQ','BE','BZ','SM','ST','SZ')
          AND open >= 0 AND high >= GREATEST(open, low, close) AND low <= LEAST(open, high, close)
          AND close >= 0 AND volume >= 0 AND turnover >= 0
        ORDER BY trade_date, (series = 'EQ') DESC
    """)
    with ENGINE.connect() as connection:
        frame = pd.read_sql_query(query, connection, params={"symbol": symbol.upper(), "start_date": start_date.date(), "end_date": end})
    if not frame.empty:
        frame["trade_date"] = pd.to_datetime(frame["trade_date"], errors="raise")
        frame = frame.drop_duplicates("trade_date", keep="first")
        frame = adjust_prices(frame)
    return frame


def search_symbols(term: str) -> list[str]:
    if len(term.strip()) < 1:
        return []
    with ENGINE.connect() as connection:
        values = connection.execute(text("SELECT DISTINCT symbol FROM daily_prices WHERE source_segment='MAIN_BOARD' AND series IN ('EQ','BE','BZ','SM','ST','SZ') AND symbol ILIKE :q ORDER BY symbol LIMIT 15"), {"q": f"{term.strip().upper()}%"}).scalars().all()
    return list(values)


def json_safe(value):
    if isinstance(value, (pd.Timestamp, date)):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    if pd.isna(value):
        return None
    return value


def security_price_metrics(frame: pd.DataFrame, start: str, end: str) -> dict:
    """Compute primary-security price KPIs from valid adjusted closes in range.

    Missing, non-finite, zero, and negative adjusted closes are excluded. Range
    endpoints are the first and last valid observations on or inside the
    requested inclusive date boundaries. Drawdown starts from the first valid
    close in that range, independently of strategy or comparison data.
    """
    if "adjusted_close" not in frame or "trade_date" not in frame:
        raise ValueError("Security KPIs require trade_date and adjusted_close")
    start_date, end_date = pd.Timestamp(start), pd.Timestamp(end)
    dates = pd.to_datetime(frame["trade_date"], errors="coerce")
    closes = pd.to_numeric(frame["adjusted_close"], errors="coerce")
    mask = dates.between(start_date, end_date, inclusive="both")
    mask &= closes.gt(0) & np.isfinite(closes)
    valid = pd.DataFrame({"trade_date": dates[mask], "adjusted_close": closes[mask]})
    valid = valid.sort_values("trade_date", kind="stable")
    if valid.empty:
        return {"period_return": None, "max_drawdown": None, "observations": 0,
                "first_trade_date": None, "last_trade_date": None,
                "price_basis": "corporate-action-adjusted closing prices"}
    prices = valid["adjusted_close"]
    running_peak = prices.cummax()
    return {"period_return": float(prices.iloc[-1] / prices.iloc[0] - 1),
            "max_drawdown": float((prices / running_peak - 1).min()),
            "observations": int(len(valid)),
            "first_trade_date": valid["trade_date"].iloc[0],
            "last_trade_date": valid["trade_date"].iloc[-1],
            "price_basis": "corporate-action-adjusted closing prices"}


def compare_price_series(primary: pd.DataFrame, comparison: pd.DataFrame,
                         start: str, end: str, minimum_observations: int = 2) -> tuple[list[dict], dict]:
    """Index two adjusted closing-price series on their common observed dates.

    No prices are filled. Both series use the first valid common trading date as
    index 100, and date-to-date returns use successive common observations.
    Fewer than two common dates is reported as insufficient for performance.
    """
    def valid_rows(frame: pd.DataFrame) -> pd.DataFrame:
        if not {"trade_date", "adjusted_close"}.issubset(frame.columns):
            return pd.DataFrame(columns=["trade_date", "adjusted_close"])
        dates = pd.to_datetime(frame["trade_date"], errors="coerce")
        closes = pd.to_numeric(frame["adjusted_close"], errors="coerce")
        mask = dates.between(pd.Timestamp(start), pd.Timestamp(end), inclusive="both")
        mask &= closes.gt(0) & np.isfinite(closes)
        result = pd.DataFrame({"trade_date": dates[mask], "adjusted_close": closes[mask]})
        return result.drop_duplicates("trade_date", keep="first").sort_values("trade_date", kind="stable")

    left = valid_rows(primary).rename(columns={"adjusted_close": "primary_close"})
    right = valid_rows(comparison).rename(columns={"adjusted_close": "comparison_close"})
    common = left.merge(right, on="trade_date", how="inner", validate="one_to_one").sort_values("trade_date", kind="stable")
    primary_count, comparison_count, common_count = len(left), len(right), len(common)
    status = "ready" if common_count >= minimum_observations else "insufficient_common_observations"
    summary = {"status": status, "primary_observations": primary_count,
               "comparison_observations": comparison_count, "common_observations": common_count,
               "primary_only_dates": primary_count - common_count,
               "comparison_only_dates": comparison_count - common_count,
               "common_start_date": common["trade_date"].iloc[0] if common_count else None,
               "common_end_date": common["trade_date"].iloc[-1] if common_count else None,
               "primary_period_return": None, "comparison_period_return": None,
               "index_base": 100.0, "price_basis": "corporate-action-adjusted closing prices"}
    if common_count < minimum_observations:
        return [], summary
    primary_index = common["primary_close"] / common["primary_close"].iloc[0] * 100
    comparison_index = common["comparison_close"] / common["comparison_close"].iloc[0] * 100
    primary_returns = common["primary_close"].pct_change(fill_method=None)
    comparison_returns = common["comparison_close"].pct_change(fill_method=None)
    def nullable_return(value):
        return None if pd.isna(value) else float(value)

    points = [{"trade_date": json_safe(row.trade_date),
               "primary_indexed_close": float(primary_index.iloc[i]),
               "indexed_close": float(comparison_index.iloc[i]),
               "primary_return": nullable_return(primary_returns.iloc[i]),
               "comparison_return": nullable_return(comparison_returns.iloc[i])}
              for i, row in enumerate(common.itertuples())]
    summary["primary_period_return"] = float(primary_index.iloc[-1] / 100 - 1)
    summary["comparison_period_return"] = float(comparison_index.iloc[-1] / 100 - 1)
    return points, summary


def series_payload(args: dict) -> dict:
    symbol = args.get("symbol", [""])[0].strip().upper()
    start = args.get("start", ["2016-12-01"])[0]
    end = args.get("end", ["2026-12-22"])[0]
    compare = args.get("compare", [""])[0].strip().upper()
    if not symbol:
        raise ValueError("Choose a security symbol")
    if pd.Timestamp(start) > pd.Timestamp(end):
        raise ValueError("Start date must be before end date")
    frame = query_series(symbol, start, end)
    if frame.empty:
        raise LookupError(f"No MAIN_BOARD prices found for {symbol} in this range")
    features = indicators(frame)
    selected = features.loc[features["trade_date"].between(start, end)].copy()
    if selected.empty:
        raise LookupError(f"No observations in range for {symbol}")
    last = selected.iloc[-1]
    security_metrics = security_price_metrics(frame, start, end)
    signal = explain_signal(last)
    signal_rows = selected.apply(explain_signal, axis=1, result_type="expand")
    selected = pd.concat([selected, signal_rows.add_prefix("signal_")], axis=1)
    comparison_frame = query_series(compare, start, end) if compare and compare != symbol else pd.DataFrame()
    if compare and compare != symbol:
        comparison, comparison_summary = compare_price_series(frame, comparison_frame, start, end)
        if comparison_frame.empty:
            comparison_summary["status"] = "no_comparison_observations"
    else:
        comparison = []
        comparison_summary = {"status": "same_as_primary" if compare == symbol else "not_requested",
                              "primary_observations": 0, "comparison_observations": 0,
                              "common_observations": 0, "primary_only_dates": 0,
                              "comparison_only_dates": 0, "common_start_date": None,
                              "common_end_date": None, "primary_period_return": None,
                              "comparison_period_return": None, "index_base": 100.0,
                              "price_basis": "corporate-action-adjusted closing prices"}
    # A comparison is display-only. The strategy and its buy-and-hold benchmark
    # always use the selected primary security alone.
    bt, metrics = backtest(frame)
    bt_view = bt.loc[bt["trade_date"].between(start, end),
                     ["trade_date", "equity_curve", "benchmark_equity", "strategy_return", "position"]].copy()
    if not bt_view.empty:
        before_start = bt.loc[bt["trade_date"] < pd.Timestamp(start)]
        strategy_base = float(before_start["equity_curve"].iloc[-1]) if not before_start.empty else 1.0
        benchmark_base = float(before_start["benchmark_equity"].iloc[-1]) if not before_start.empty else 1.0
        bt_view["equity_curve"] /= strategy_base
        bt_view["benchmark_equity"] /= benchmark_base
        metrics["total_return"] = float((1 + bt_view["strategy_return"].fillna(0)).prod() - 1)
        selected_benchmark = bt.loc[bt["trade_date"].between(start, end), "benchmark_return"]
        metrics["benchmark_return"] = float((1 + selected_benchmark.fillna(0)).prod() - 1)
        strat_curve = (1 + bt_view["strategy_return"].fillna(0)).cumprod()
        peak = pd.concat([pd.Series([1.0]), strat_curve.reset_index(drop=True)]).cummax().iloc[1:].reset_index(drop=True)
        metrics["max_drawdown"] = float((strat_curve.reset_index(drop=True) / peak - 1).min())
        metrics["sharpe_annualized"] = float(bt_view["strategy_return"].mean() / bt_view["strategy_return"].std(ddof=1) * (252 ** 0.5)) if len(bt_view) > 1 and bt_view["strategy_return"].std(ddof=1) else None
        prior_position = bt.loc[bt["trade_date"] < pd.Timestamp(start), "position"]
        prior = float(prior_position.iloc[-1]) if len(prior_position) else 0.0
        positions = bt.loc[bt["trade_date"].between(start, end), "position"]
        position_values = positions.reset_index(drop=True)
        changes = position_values.diff().fillna(position_values.iloc[0] - prior) if len(position_values) else position_values
        entries = [i for i, value in enumerate(changes) if value > 0]
        exits = [i for i, value in enumerate(changes) if value < 0]
        metrics["trades"] = len(entries)
        closed_returns = []
        selected_returns = bt_view["strategy_return"].reset_index(drop=True)
        for entry in entries:
            following = [i for i in exits if i > entry]
            if following:
                exit_index = following[0]
                closed_returns.append(float((1 + selected_returns.iloc[entry:exit_index + 1].fillna(0)).prod() - 1))
        metrics["completed_trades"] = len(closed_returns)
        metrics["win_rate"] = float(sum(value > 0 for value in closed_returns) / len(closed_returns)) if closed_returns else None
        metrics["benchmark_type"] = "primary_security_buy_and_hold"
        metrics["benchmark_constituents"] = [symbol]
        metrics["benchmark_missing_observations"] = "no forward fill; close-to-close return is measured from the prior valid close"
    columns = ["trade_date", "open", "high", "low", "close", "raw_open", "raw_high", "raw_low", "raw_close", "adjusted_open", "adjusted_high", "adjusted_low", "adjusted_close", "raw_previous_close", "previous_close", "adjusted_previous_close", "price_adjustment_factor", "volume", "daily_return", "sma_20", "sma_50", "sma_200", "rsi_14", "macd", "macd_signal", "volatility_20", "drawdown", "signal_signal", "signal_score", "signal_confidence"]
    points = [{k: json_safe(v) for k, v in row.items()} for row in selected[columns].to_dict("records")]
    backtest_points = [{k: json_safe(v) for k, v in row.items()} for row in bt_view.to_dict("records")]
    return {"symbol": symbol, "series": str(last.get("series", "")), "data": points, "backtest": backtest_points,
            "signal": signal, "metrics": metrics, "security_metrics": security_metrics,
            "comparison_symbol": compare, "comparison": comparison, "comparison_summary": comparison_summary,
            "range": {"start": start, "end": end}, "observations": len(selected)}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/search":
            self.respond(200, {"symbols": search_symbols(parse_qs(parsed.query).get("q", [""])[0])})
        elif parsed.path == "/api/series":
            try:
                self.respond(200, series_payload(parse_qs(parsed.query)))
            except LookupError as exc:
                self.respond(404, {"error": str(exc)})
            except (ValueError, TypeError) as exc:
                self.respond(400, {"error": str(exc)})
            except Exception:
                self.respond(500, {"error": "Database query failed. Check PostgreSQL connectivity and the daily_prices table."})
        elif parsed.path == "/plotly.min.js":
            from plotly.offline import get_plotlyjs
            body = get_plotlyjs().encode()
            self.send_response(200); self.send_header("Content-Type", "application/javascript; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        elif parsed.path in ("/", "/index.html", "/app.js", "/app.css"):
            name = "index.html" if parsed.path in ("/", "/index.html") else parsed.path.lstrip("/")
            path = ASSETS / name
            if not path.exists():
                self.respond(404, {"error": "Application asset missing"}); return
            body = path.read_bytes()
            kind = "text/html; charset=utf-8" if name.endswith(".html") else "text/javascript; charset=utf-8" if name.endswith(".js") else "text/css; charset=utf-8"
            self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        else:
            self.respond(404, {"error": "Not found"})

    def respond(self, status, payload):
        body = json.dumps(payload, default=json_safe, allow_nan=False).encode()
        self.send_response(status); self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} {fmt % args}", flush=True)


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 8050), Handler)
    print("Equity Intelligence Platform at http://127.0.0.1:8050", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
