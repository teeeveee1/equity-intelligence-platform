from pathlib import Path

import pandas as pd
import pytest

from src.cleaning.adjust_corporate_actions import (
    ADJUSTMENT_VERSION,
    LEDGER_PATH,
    adjust_prices,
    load_corporate_action_ledger,
)


@pytest.fixture(scope="module")
def ledger():
    return load_corporate_action_ledger()


@pytest.mark.parametrize(
    ("action_id", "symbol", "prior_date", "ex_date", "prior_close", "ex_close"),
    [
        ("RELIANCE_BONUS_2017", "RELIANCE", "2017-09-06", "2017-09-07", 1645.40, 818.10),
        ("TCS_BONUS_2018", "TCS", "2018-05-30", "2018-05-31", 3514.10, 1741.05),
        ("RELIANCE_BONUS_2024", "RELIANCE", "2024-10-25", "2024-10-28", 2655.70, 1334.35),
    ],
)
def test_bonus_adjustment_factor_and_ex_date_continuity(
    ledger, action_id, symbol, prior_date, ex_date, prior_close, ex_close
):
    action = ledger.loc[ledger.action_id.eq(action_id)]
    assert len(action) == 1
    assert action.price_adjustment_factor.iloc[0] == pytest.approx(0.5)
    ex_day = pd.Timestamp(ex_date)
    frame = pd.DataFrame(
        [
            {"trade_date": pd.Timestamp(prior_date), "symbol": symbol, "series": "EQ", "source_segment": "MAIN_BOARD",
             "open": prior_close, "high": prior_close + 10, "low": prior_close - 10, "close": prior_close,
             "previous_close": prior_close - 5},
            {"trade_date": ex_day, "symbol": symbol, "series": "EQ", "source_segment": "MAIN_BOARD",
             "open": ex_close - 5, "high": ex_close + 10, "low": ex_close - 10, "close": ex_close,
             "previous_close": prior_close},
        ]
    )
    adjusted = adjust_prices(frame, action)
    assert adjusted.loc[0, "adjusted_close"] == pytest.approx(prior_close * 0.5)
    assert adjusted.loc[1, "adjusted_previous_close"] == pytest.approx(adjusted.loc[0, "adjusted_close"])
    assert adjusted.loc[1, "price_adjustment_factor"] == pytest.approx(1.0)
    assert adjusted.loc[1, "adjusted_close"] == pytest.approx(ex_close)
    assert (adjusted.adjusted_high >= adjusted[["adjusted_open", "adjusted_low", "adjusted_close"]].max(axis=1)).all()
    assert (adjusted.adjusted_low <= adjusted[["adjusted_open", "adjusted_high", "adjusted_close"]].min(axis=1)).all()


def test_jio_financial_demerger_facts_factor_and_continuity(ledger):
    action = ledger.loc[ledger.action_id.eq("RELIANCE_JFSL_DEMERGER_2023")]
    assert len(action) == 1
    event = action.iloc[0]
    assert event.appointed_date == "2023-03-31"
    assert event.scheme_effective_date == "2023-07-01"
    assert event.ex_date == pd.Timestamp("2023-07-20")
    assert event.record_date == "2023-07-20"
    assert event.listing_date == "2023-08-21"
    assert event.new_shares_per_old_share == 1
    assert event.pre_event_close == pytest.approx(2841.85)
    assert event.post_event_discovered_price == pytest.approx(2580.00)
    assert event.related_value_per_parent_share == pytest.approx(261.85)
    expected_factor = 2580.00 / 2841.85
    assert event.price_adjustment_factor == pytest.approx(expected_factor)
    assert event.fact_status == "CONFIRMED"
    assert event.factor_status == "DERIVED_FROM_NSE_PRICE_DISCOVERY"
    assert "cm19JUL2023bhav.csv" in event.source_references
    assert "cm20JUL2023bhav.csv" in event.source_references

    frame = pd.DataFrame(
        [
            {"trade_date": "2023-07-19", "symbol": "RELIANCE", "series": "EQ", "source_segment": "MAIN_BOARD",
             "open": 2830.0, "high": 2856.0, "low": 2797.0, "close": 2841.85, "previous_close": 2820.45},
            {"trade_date": "2023-07-20", "symbol": "RELIANCE", "series": "EQ", "source_segment": "MAIN_BOARD",
             "open": 2580.0, "high": 2630.95, "low": 2580.0, "close": 2619.85, "previous_close": 2841.85},
        ]
    )
    adjusted = adjust_prices(frame, action)
    assert adjusted.loc[0, "adjusted_close"] == pytest.approx(2580.0)
    assert adjusted.loc[1, "adjusted_previous_close"] == pytest.approx(2580.0)
    assert adjusted.loc[1, "adjusted_close"] == pytest.approx(2619.85)
    assert (adjusted.adjusted_high >= adjusted[["adjusted_open", "adjusted_low", "adjusted_close"]].max(axis=1)).all()
    assert (adjusted.adjusted_low <= adjusted[["adjusted_open", "adjusted_high", "adjusted_close"]].min(axis=1)).all()


def test_factors_compound_only_before_each_ex_date(ledger):
    frame = pd.DataFrame(
        [
            {"trade_date": "2017-09-06", "symbol": "RELIANCE", "series": "EQ", "source_segment": "MAIN_BOARD",
             "open": 1000.0, "high": 1010.0, "low": 990.0, "close": 1000.0},
            {"trade_date": "2017-09-07", "symbol": "RELIANCE", "series": "EQ", "source_segment": "MAIN_BOARD",
             "open": 500.0, "high": 505.0, "low": 495.0, "close": 500.0},
            {"trade_date": "2023-07-20", "symbol": "RELIANCE", "series": "EQ", "source_segment": "MAIN_BOARD",
             "open": 2580.0, "high": 2631.0, "low": 2580.0, "close": 2620.0},
            {"trade_date": "2024-10-28", "symbol": "RELIANCE", "series": "EQ", "source_segment": "MAIN_BOARD",
             "open": 1337.0, "high": 1353.0, "low": 1322.1, "close": 1334.35},
            {"trade_date": "2024-10-29", "symbol": "RELIANCE", "series": "EQ", "source_segment": "MAIN_BOARD",
             "open": 1328.1, "high": 1343.2, "low": 1320.3, "close": 1340.0},
        ]
    )
    adjusted = adjust_prices(frame, ledger)
    demerger_factor = 2580.0 / 2841.85
    assert adjusted.loc[0, "price_adjustment_factor"] == pytest.approx(0.5 * demerger_factor * 0.5)
    assert adjusted.loc[1, "price_adjustment_factor"] == pytest.approx(demerger_factor * 0.5)
    assert adjusted.loc[2, "price_adjustment_factor"] == pytest.approx(0.5)
    assert adjusted.loc[3, "price_adjustment_factor"] == pytest.approx(1.0)
    assert adjusted.loc[4, "price_adjustment_factor"] == pytest.approx(1.0)


def test_adjustment_preserves_raw_input_ohlc_and_is_reproducible(ledger):
    frame = pd.DataFrame(
        [
            {"trade_date": "2017-09-06", "symbol": "RELIANCE", "series": "EQ", "source_segment": "MAIN_BOARD",
             "open": 1626.4, "high": 1652.5, "low": 1622.8, "close": 1645.4, "previous_close": 1632.6},
            {"trade_date": "2017-09-07", "symbol": "RELIANCE", "series": "EQ", "source_segment": "MAIN_BOARD",
             "open": 823.0, "high": 832.5, "low": 815.0, "close": 818.1, "previous_close": 1645.4},
        ]
    )
    original = frame.copy(deep=True)
    first = adjust_prices(frame, ledger)
    second = adjust_prices(first, ledger)
    pd.testing.assert_frame_equal(frame, original)
    pd.testing.assert_frame_equal(first, second)
    assert first.corporate_action_adjustment_version.eq(ADJUSTMENT_VERSION).all()
    for prefix in ("adjusted",):
        assert (first[f"{prefix}_high"] >= first[[f"{prefix}_{c}" for c in ("open", "low", "close")]].max(axis=1)).all()
        assert (first[f"{prefix}_low"] <= first[[f"{prefix}_{c}" for c in ("open", "high", "close")]].min(axis=1)).all()
    assert Path(LEDGER_PATH).is_file()


def test_non_equity_series_and_other_segments_are_not_adjusted(ledger):
    frame = pd.DataFrame(
        [
            {"trade_date": "2017-09-06", "symbol": "RELIANCE", "series": "N1", "source_segment": "MAIN_BOARD",
             "open": 1000.0, "high": 1010.0, "low": 990.0, "close": 1000.0},
            {"trade_date": "2017-09-06", "symbol": "RELIANCE", "series": "EQ", "source_segment": "SME",
             "open": 1000.0, "high": 1010.0, "low": 990.0, "close": 1000.0},
        ]
    )
    adjusted = adjust_prices(frame, ledger)
    assert adjusted.price_adjustment_factor.tolist() == [1.0, 1.0]


def test_ledger_contains_only_the_four_scoped_confirmed_actions(ledger):
    assert set(ledger.action_id) == {
        "RELIANCE_BONUS_2017",
        "TCS_BONUS_2018",
        "RELIANCE_JFSL_DEMERGER_2023",
        "RELIANCE_BONUS_2024",
    }
    assert ledger.fact_status.eq("CONFIRMED").all()
    assert ledger.source_references.notna().all()
