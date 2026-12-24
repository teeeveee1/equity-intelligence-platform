import numpy as np
import pandas as pd

from src.app import server


def test_plotly_api_payload_uses_requested_range_and_exposes_signal_and_strategy(monkeypatch):
    dates = pd.date_range("2020-01-01", periods=90, freq="B")
    base = pd.DataFrame({"trade_date":dates, "symbol":"TEST", "series":"EQ",
                         "open":np.arange(100.0,190.0), "high":np.arange(101.0,191.0),
                         "low":np.arange(99.0,189.0), "close":np.arange(100.0,190.0),
                         "previous_close":np.arange(99.0,189.0), "volume":1000, "turnover":100000})
    def query(symbol, start, end):
        frame = base.copy()
        frame["symbol"] = symbol
        frame["close"] *= 2 if symbol == "OTHER" else 1
        frame["open"] *= 2 if symbol == "OTHER" else 1
        frame["high"] *= 2 if symbol == "OTHER" else 1
        frame["low"] *= 2 if symbol == "OTHER" else 1
        return server.adjust_prices(frame)
    monkeypatch.setattr(server, "query_series", query)
    result = server.series_payload({"symbol":["TEST"], "start":["2020-02-01"], "end":["2020-04-30"], "compare":["OTHER"]})
    assert result["observations"] > 0
    assert result["data"][-1]["trade_date"][:10] <= "2020-04-30"
    assert result["data"][-1]["signal_signal"] in {"BUY", "SELL", "HOLD"}
    assert result["backtest"][-1]["benchmark_equity"] is not None
    assert result["comparison_symbol"] == "OTHER"
    assert result["comparison"]
    assert "raw_close" in result["data"][-1]
    assert "adjusted_close" in result["data"][-1]
    assert result["data"][-1]["close"] == result["data"][-1]["adjusted_close"]
    prices = [row["adjusted_close"] for row in result["data"]]
    expected_return = prices[-1] / prices[0] - 1
    expected_drawdown = min(price / max(prices[:index + 1]) - 1 for index, price in enumerate(prices))
    assert result["security_metrics"]["period_return"] == expected_return
    assert result["security_metrics"]["max_drawdown"] == expected_drawdown

    primary_only = server.series_payload({"symbol":["TEST"], "start":["2020-02-01"], "end":["2020-04-30"]})
    assert primary_only["security_metrics"] == result["security_metrics"]
