import pandas as pd
import pytest

from src.app.server import compare_price_series


def prices(dates, closes):
    return pd.DataFrame({"trade_date": pd.to_datetime(dates), "adjusted_close": closes})


def test_indexed_comparison_and_returns_match_independent_calculations():
    primary = prices(["2025-01-01", "2025-01-02", "2025-01-03"], [100.0, 110.0, 99.0])
    comparison = prices(["2025-01-01", "2025-01-02", "2025-01-03"], [50.0, 60.0, 75.0])
    points, summary = compare_price_series(primary, comparison, "2025-01-01", "2025-01-03")
    assert [point["primary_indexed_close"] for point in points] == pytest.approx([100, 110, 99])
    assert [point["indexed_close"] for point in points] == pytest.approx([100, 120, 150])
    assert points[0]["primary_return"] is None
    assert points[0]["comparison_return"] is None
    assert points[1]["primary_return"] == pytest.approx(0.10)
    assert points[1]["comparison_return"] == pytest.approx(0.20)
    assert points[2]["primary_return"] == pytest.approx(-0.10)
    assert points[2]["comparison_return"] == pytest.approx(0.25)
    assert summary["primary_period_return"] == pytest.approx(-0.01)
    assert summary["comparison_period_return"] == pytest.approx(0.50)


def test_different_trading_dates_use_inner_alignment_without_forward_filling():
    primary = prices(["2025-01-01", "2025-01-02", "2025-01-04", "2025-01-05"],
                     [100.0, 110.0, 121.0, 133.1])
    comparison = prices(["2025-01-01", "2025-01-03", "2025-01-04", "2025-01-05"],
                        [50.0, 55.0, 60.5, 66.55])
    points, summary = compare_price_series(primary, comparison, "2025-01-01", "2025-01-05")
    assert [point["trade_date"] for point in points] == ["2025-01-01T00:00:00", "2025-01-04T00:00:00", "2025-01-05T00:00:00"]
    assert [point["primary_indexed_close"] for point in points] == pytest.approx([100, 121, 133.1])
    assert [point["indexed_close"] for point in points] == pytest.approx([100, 121, 133.1])
    assert points[1]["primary_return"] == pytest.approx(0.21)
    assert points[1]["comparison_return"] == pytest.approx(0.21)
    assert summary["primary_only_dates"] == 1
    assert summary["comparison_only_dates"] == 1
    assert summary["common_observations"] == 3


def test_invalid_observations_are_omitted_not_filled_or_given_returns():
    primary = prices(["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04"],
                     [100.0, None, 0.0, 121.0])
    comparison = prices(["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04"],
                        [50.0, 55.0, None, 60.5])
    points, summary = compare_price_series(primary, comparison, "2025-01-01", "2025-01-04")
    assert [point["trade_date"] for point in points] == ["2025-01-01T00:00:00", "2025-01-04T00:00:00"]
    assert points[1]["primary_return"] == pytest.approx(0.21)
    assert points[1]["comparison_return"] == pytest.approx(0.21)
    assert summary["primary_observations"] == 2
    assert summary["comparison_observations"] == 3
    assert summary["comparison_only_dates"] == 1


def test_one_or_zero_common_dates_are_reported_insufficient():
    primary = prices(["2025-01-01", "2025-01-02"], [100.0, 110.0])
    comparison = prices(["2025-01-02", "2025-01-03"], [50.0, 55.0])
    points, summary = compare_price_series(primary, comparison, "2025-01-01", "2025-01-03")
    assert points == []
    assert summary["status"] == "insufficient_common_observations"
    assert summary["common_observations"] == 1

    empty_points, empty_summary = compare_price_series(primary, prices([], []), "2025-01-01", "2025-01-03")
    assert empty_points == []
    assert empty_summary["status"] == "insufficient_common_observations"
    assert empty_summary["common_observations"] == 0

