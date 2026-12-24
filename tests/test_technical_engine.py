import numpy as np
import pandas as pd

from src.analysis.technical_engine import backtest, explain_signal, indicators, portfolio_backtest


def prices(n=80):
    return pd.DataFrame({
        "trade_date": pd.date_range("2020-01-01", periods=n, freq="B"),
        "symbol": "TEST",
        "close": np.arange(100.0, 100.0 + n),
        "volume": np.arange(1000, 1000 + n),
    })


def test_indicators_have_expected_warmup_and_values():
    result = indicators(prices())
    assert pd.isna(result.loc[0, "daily_return"])
    assert pd.isna(result.loc[18, "sma_20"])
    assert result.loc[19, "sma_20"] == 109.5
    assert result.loc[19, "rsi_14"] == 100
    assert result.loc[0, "trend"] == "UNKNOWN"
    assert result.loc[49, "trend"] == "UP"
    assert result.loc[79, "drawdown"] == 0


def test_rsi_uses_wilder_simple_average_seed():
    close = [100.0]
    for change in range(1, 15):
        close.append(close[-1] + change)
    close.append(close[-1] - 1)
    frame = pd.DataFrame({"trade_date":pd.date_range("2022-01-01", periods=len(close), freq="B"),
                          "symbol":"TEST", "close":close, "volume":1})
    actual = indicators(frame).loc[15, "rsi_14"]
    expected = 100 - 100 / (1 + ((7.5 * 13 / 14) / (1 / 14)))
    assert abs(actual - expected) < 1e-10


def test_signal_is_neutral_until_warmup_then_explains_components():
    result = indicators(prices())
    cold = explain_signal(result.iloc[20])
    hot = explain_signal(result.iloc[-1])
    assert cold["signal"] == "HOLD"
    assert "Insufficient" in cold["explanation"]
    assert hot["signal"] in {"BUY", "HOLD", "SELL"}
    assert "MACD" in hot["explanation"] and hot["invalidation"]


def test_backtest_executes_on_next_session_and_accounts_for_costs():
    result, metrics = backtest(prices(), fee_bps=10, slippage_bps=5)
    assert result.loc[49, "desired_position"] == 1
    assert result.loc[49, "position"] == 0
    assert result.loc[50, "position"] == 1
    assert result.loc[50, "strategy_return"] < result.loc[50, "daily_return"]
    assert metrics["fee_bps"] == 10
    assert metrics["slippage_bps"] == 5
    assert metrics["trades"] >= 1


def test_multiple_symbols_do_not_leak_returns_or_rolling_history():
    a = prices(30)
    b = prices(30).assign(symbol="OTHER", close=lambda d: d.close * 2)
    result = indicators(pd.concat([a, b], ignore_index=True))
    other = result[result.symbol.eq("OTHER")].reset_index(drop=True)
    assert pd.isna(other.loc[0, "daily_return"])
    assert other.loc[19, "sma_20"] == 219


def test_equal_weight_portfolio_starts_positions_next_session():
    a = prices(70)
    b = prices(70).assign(symbol="OTHER", close=lambda d: d.close * 2)
    result, metrics = portfolio_backtest(pd.concat([a, b], ignore_index=True))
    assert result.loc[49, "active_securities"] == 0
    assert result.loc[50, "active_securities"] == 2
    assert result.loc[50, "gross_exposure"] == 1
    assert metrics["portfolio_symbols"] == 2
    assert metrics["entries"] == 2
    assert metrics["strategy"].startswith("equal-weight")
