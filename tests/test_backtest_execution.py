import numpy as np
import pandas as pd
import pytest

from src.analysis.technical_engine import backtest, portfolio_backtest


def trend_into_open_entry():
    dates = pd.date_range("2024-01-01", periods=52, freq="B")
    close = list(np.arange(100.0, 150.0)) + [220.0, 242.0]
    open_ = [value for value in close]
    open_[50] = 200.0
    open_[51] = 220.0
    return pd.DataFrame({"trade_date": dates, "symbol": "A", "open": open_, "close": close,
                         "volume": 1000})


def test_signal_at_close_executes_next_open_and_does_not_earn_prior_overnight_move():
    frame = trend_into_open_entry()
    result, _ = backtest(frame, fee_bps=0, slippage_bps=0)
    entry = result.iloc[50]
    expected_intraday = 220.0 / 200.0 - 1
    expected_overnight = 200.0 / 149.0 - 1
    assert result.iloc[49]["desired_position"] == 1
    assert entry["execution_type"] == "NEXT_OPEN"
    assert entry["execution_price"] == pytest.approx(200.0)
    assert entry["position"] == 1
    assert entry["overnight_return"] == pytest.approx(expected_overnight)
    assert entry["intraday_return"] == pytest.approx(expected_intraday)
    assert entry["strategy_return"] == pytest.approx(expected_intraday)


def test_cost_and_return_compounding_match_independent_calculation():
    result, metrics = backtest(trend_into_open_entry(), fee_bps=10, slippage_bps=5)
    expected_entry = (1 - 15 / 10_000) * (1 + 10 / 100) - 1
    expected_total = (1 + expected_entry) * (1 + 10 / 100) - 1
    assert result.iloc[50]["turnover"] == pytest.approx(1.0)
    assert result.iloc[50]["transaction_cost"] == pytest.approx(0.0015)
    assert result.iloc[50]["strategy_return"] == pytest.approx(expected_entry)
    assert metrics["total_return"] == pytest.approx(expected_total)
    assert metrics["benchmark_return"] == pytest.approx(242.0 / 100.0 - 1)


def test_strategy_drawdown_uses_initial_equity_peak_and_is_separate_from_benchmark():
    frame = pd.DataFrame({
        "trade_date": pd.date_range("2024-01-01", periods=3, freq="B"),
        "symbol": "A", "open": [100.0, 110.0, 100.0], "close": [100.0, 110.0, 90.0],
        "daily_return": [np.nan, 0.1, 90 / 110 - 1], "sma_50": [90.0, 100.0, 100.0],
    })
    result, metrics = backtest(frame, fee_bps=0, slippage_bps=0)
    expected_equity = [1.0, 1.0, 100 / 110 * 90 / 100]
    expected_drawdown = expected_equity[-1] / max(expected_equity) - 1
    assert result["equity_curve"].tolist() == pytest.approx(expected_equity)
    assert metrics["max_drawdown"] == pytest.approx(expected_drawdown)
    assert metrics["benchmark_return"] == pytest.approx(90 / 100 - 1)
    assert metrics["total_return"] == pytest.approx(expected_equity[-1] - 1)
    assert metrics["total_return"] != pytest.approx(metrics["benchmark_return"])


def test_invalid_open_defers_entry_and_missing_close_does_not_create_a_return():
    frame = pd.DataFrame({
        "trade_date": pd.date_range("2024-01-01", periods=4, freq="B"),
        "symbol": "A", "open": [100.0, np.nan, 100.0, 100.0],
        "close": [100.0, 110.0, np.nan, 120.0], "volume": 1,
        "sma_50": [90.0, 100.0, 100.0, 100.0],
        "daily_return": [np.nan, 0.1, np.nan, 0.2],
    })
    result, _ = backtest(frame, fee_bps=0, slippage_bps=0)
    assert result.loc[1, "execution_type"] == "DEFERRED_INVALID_OPEN"
    assert result.loc[1, "position"] == 0
    assert result.loc[1, "strategy_return"] == pytest.approx(0.0)
    assert pd.isna(result.loc[2, "strategy_return"])
    assert result.loc[3, "execution_type"] == "NEXT_OPEN"
    assert result.loc[3, "strategy_return"] == pytest.approx(0.2)


def test_portfolio_charges_drift_turnover_on_daily_equal_weight_rebalance():
    dates = pd.date_range("2024-01-01", periods=52, freq="B")
    close_a = list(np.arange(100.0, 150.0)) + [298.0, 298.0]
    close_b = list(np.arange(100.0, 150.0)) + [149.0, 149.0]
    open_a, open_b = close_a.copy(), close_b.copy()
    open_a[50], open_b[50] = 149.0, 149.0
    open_a[51], open_b[51] = 298.0, 149.0
    frame = pd.concat([
        pd.DataFrame({"trade_date": dates, "symbol": "A", "open": open_a, "close": close_a, "volume": 1}),
        pd.DataFrame({"trade_date": dates, "symbol": "B", "open": open_b, "close": close_b, "volume": 1}),
    ], ignore_index=True)
    result, _ = portfolio_backtest(frame, fee_bps=10, slippage_bps=5)
    drift_turnover = 1 / 3
    expected_cost = drift_turnover * 15 / 10_000
    assert result.loc[50, "gross_exposure"] == pytest.approx(1.0)
    assert result.loc[50, "strategy_return"] == pytest.approx((1 - 0.0015) * 1.5 - 1)
    assert result.loc[51, "turnover"] == pytest.approx(drift_turnover)
    assert result.loc[51, "transaction_cost"] == pytest.approx(expected_cost)
    assert result.loc[51, "strategy_return"] == pytest.approx(-expected_cost)


def test_portfolio_cash_is_explicit_and_earns_zero_when_no_signal_is_active():
    dates = pd.date_range("2024-01-01", periods=52, freq="B")
    close = np.arange(150.0, 98.0, -1.0)
    frame = pd.DataFrame({"trade_date": dates, "symbol": "A", "open": close,
                          "close": close, "volume": 1})
    result, metrics = portfolio_backtest(frame, fee_bps=0, slippage_bps=0)
    assert result.iloc[-1]["active_securities"] == 0
    assert result.iloc[-1]["cash_weight"] == pytest.approx(1.0)
    assert result.iloc[-1]["strategy_return"] == pytest.approx(0.0)
    assert metrics["cash_treatment"] == "uninvested weight remains cash and earns 0%"

