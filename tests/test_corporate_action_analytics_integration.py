import pandas as pd
import pytest

from src.analysis.build_bi_exports import (
    _finish_market_states,
    _finish_security_states,
    _update_market_states,
    _update_security_states,
)
from src.analysis.technical_engine import indicators
from src.cleaning.adjust_corporate_actions import adjust_prices, load_corporate_action_ledger


@pytest.mark.parametrize(
    ("action_id", "symbol", "prior_date", "ex_date", "prior_close", "ex_close"),
    [
        ("RELIANCE_BONUS_2017", "RELIANCE", "2017-09-06", "2017-09-07", 1645.40, 818.10),
        ("TCS_BONUS_2018", "TCS", "2018-05-30", "2018-05-31", 3514.10, 1741.05),
        ("RELIANCE_JFSL_DEMERGER_2023", "RELIANCE", "2023-07-19", "2023-07-20", 2841.85, 2619.85),
        ("RELIANCE_BONUS_2024", "RELIANCE", "2024-10-25", "2024-10-28", 2655.70, 1334.35),
    ],
)
def test_adjusted_analytics_and_bi_exports_have_no_action_discontinuity(
    action_id, symbol, prior_date, ex_date, prior_close, ex_close
):
    ledger = load_corporate_action_ledger()
    action = ledger.loc[ledger.action_id.eq(action_id)]
    assert len(action) == 1
    raw = pd.DataFrame([
        {"trade_date": prior_date, "symbol": symbol, "series": "EQ", "source_segment": "MAIN_BOARD",
         "open": prior_close, "high": prior_close + 10, "low": prior_close - 10,
         "close": prior_close, "previous_close": prior_close - 5, "volume": 100, "turnover": 1000},
        {"trade_date": ex_date, "symbol": symbol, "series": "EQ", "source_segment": "MAIN_BOARD",
         "open": ex_close - 5, "high": ex_close + 10, "low": ex_close - 10,
         "close": ex_close, "previous_close": prior_close, "volume": 120, "turnover": 1200},
    ])
    original = raw.copy(deep=True)

    adjusted = adjust_prices(raw, ledger)
    repeated = adjust_prices(adjusted, ledger)
    pd.testing.assert_frame_equal(raw, original)
    pd.testing.assert_frame_equal(adjusted, repeated)

    features = indicators(adjusted)
    prior, ex = features.iloc[0], features.iloc[1]
    expected_return = ex["adjusted_close"] / prior["adjusted_close"] - 1
    assert prior["close"] == pytest.approx(prior["adjusted_close"])
    assert prior["raw_close"] == pytest.approx(prior_close)
    assert ex["raw_close"] == pytest.approx(ex_close)
    assert ex["adjusted_previous_close"] == pytest.approx(prior["adjusted_close"])
    assert ex["daily_return"] == pytest.approx(expected_return)
    assert ex["daily_return"] == pytest.approx(ex["adjusted_close"] / ex["adjusted_previous_close"] - 1)
    assert abs(ex["daily_return"]) < 0.05
    for prefix in ("adjusted",):
        assert (features[f"{prefix}_high"] >= features[[f"{prefix}_open", f"{prefix}_low", f"{prefix}_close"]].max(axis=1)).all()
        assert (features[f"{prefix}_low"] <= features[[f"{prefix}_open", f"{prefix}_high", f"{prefix}_close"]].min(axis=1)).all()

    market_states, security_states = {}, {}
    _update_market_states(market_states, adjusted)
    _update_security_states(security_states, adjusted)
    security = _finish_security_states(security_states).iloc[0]
    market = _finish_market_states(market_states)
    assert security["first_adjusted_close"] == pytest.approx(prior["adjusted_close"])
    assert security["first_raw_close"] == pytest.approx(prior_close)
    assert security["max_drawdown"] > -0.05
    assert market.iloc[1]["equal_weight_return"] == pytest.approx(expected_return)

