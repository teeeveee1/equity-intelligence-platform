import pandas as pd
import pytest

from src.app.server import security_price_metrics
from src.cleaning.adjust_corporate_actions import adjust_prices, load_corporate_action_ledger


def test_period_return_and_drawdown_match_known_adjusted_price_sequence():
    frame = pd.DataFrame({
        "trade_date": pd.date_range("2024-01-01", periods=4, freq="D"),
        "adjusted_close": [100.0, 120.0, 90.0, 110.0],
    })
    actual = security_price_metrics(frame, "2024-01-01", "2024-01-04")
    assert actual["period_return"] == pytest.approx(0.10)
    assert actual["max_drawdown"] == pytest.approx(-0.25)
    assert actual["observations"] == 4


def test_invalid_prices_are_skipped_and_date_range_is_inclusive():
    frame = pd.DataFrame({
        "trade_date": pd.date_range("2024-01-01", periods=6, freq="D"),
        "adjusted_close": [100.0, 120.0, 0.0, 90.0, float("nan"), 200.0],
    })
    actual = security_price_metrics(frame, "2024-01-02", "2024-01-05")
    assert actual["period_return"] == pytest.approx(-0.25)
    assert actual["max_drawdown"] == pytest.approx(-0.25)
    assert actual["observations"] == 2
    assert actual["first_trade_date"] == pd.Timestamp("2024-01-02")
    assert actual["last_trade_date"] == pd.Timestamp("2024-01-04")


def test_no_valid_prices_returns_null_security_kpis():
    frame = pd.DataFrame({"trade_date": ["2024-01-01"], "adjusted_close": [0.0]})
    actual = security_price_metrics(frame, "2024-01-01", "2024-01-01")
    assert actual["period_return"] is None
    assert actual["max_drawdown"] is None
    assert actual["observations"] == 0


def test_bonus_adjustment_removes_artificial_half_price_drop_from_kpis():
    raw = pd.DataFrame([
        {"trade_date": "2017-09-06", "symbol": "RELIANCE", "series": "EQ", "source_segment": "MAIN_BOARD",
         "open": 1640.0, "high": 1652.5, "low": 1622.8, "close": 1645.4, "previous_close": 1632.6},
        {"trade_date": "2017-09-07", "symbol": "RELIANCE", "series": "EQ", "source_segment": "MAIN_BOARD",
         "open": 823.0, "high": 832.5, "low": 815.0, "close": 818.1, "previous_close": 1645.4},
    ])
    ledger = load_corporate_action_ledger()
    bonus = ledger.loc[ledger.action_id.eq("RELIANCE_BONUS_2017")]
    adjusted = adjust_prices(raw, bonus)
    actual = security_price_metrics(adjusted, "2017-09-06", "2017-09-07")
    expected = (818.1 / (1645.4 * 0.5)) - 1
    assert adjusted.loc[0, "adjusted_close"] == pytest.approx(822.7)
    assert actual["period_return"] == pytest.approx(expected)
    assert actual["max_drawdown"] == pytest.approx(expected)
    assert actual["period_return"] > -0.01

