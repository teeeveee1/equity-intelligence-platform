import pandas as pd

from src.cleaning.milestone8_pipeline import _check_rows
from src.cleaning.standardize_bhavcopy import process_main_board


def test_legacy_two_digit_year_is_parsed(tmp_path):
    file = tmp_path / "legacy.csv"
    pd.DataFrame([{
        "SYMBOL":"TEST", "SERIES":"EQ", "OPEN":10, "HIGH":11, "LOW":9,
        "CLOSE":10.5, "LAST":10.5, "PREVCLOSE":10, "TOTTRDQTY":100,
        "TOTTRDVAL":1050, "TIMESTAMP":"13-JUL-20", "TOTALTRADES":8,
        "ISIN":"INE000A01000",
    }]).to_csv(file, index=False)
    out = process_main_board(file)
    assert out.trade_date.iloc[0] == pd.Timestamp("2020-07-13")


def test_quality_check_flags_bad_ohlc_and_duplicate_without_mutating_source():
    frame = pd.DataFrame([
        {"trade_date":"2024-01-02", "symbol":"A", "isin":"I", "series":"EQ", "open":10, "high":11, "low":9, "close":10, "previous_close":9, "volume":100, "turnover":1000, "last_price":10, "total_trades":2, "source_segment":"MAIN_BOARD", "instrument_type":None, "instrument_name":None, "source_file":"a.csv"},
        {"trade_date":"2024-01-02", "symbol":"A", "isin":"I", "series":"EQ", "open":10, "high":8, "low":9, "close":10, "previous_close":9, "volume":100, "turnover":1000, "last_price":10, "total_trades":2, "source_segment":"MAIN_BOARD", "instrument_type":None, "instrument_name":None, "source_file":"a.csv"},
    ])
    original = frame.copy(deep=True)
    keep, issues = _check_rows(frame, pd.Timestamp("2024-01-02"))
    assert keep.tolist() == [True, False]
    assert "invalid_ohlc" in set(issues.issue)
    assert frame.equals(original)

