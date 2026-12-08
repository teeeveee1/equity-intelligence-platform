
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "unified_nse_security_master.csv"
)


def load_data():
    return pd.read_csv(DATA_FILE)


def test_total_records():
    df = load_data()
    assert len(df) == 3235


def test_market_segments():
    df = load_data()
    assert df["MARKET_SEGMENT"].value_counts().to_dict() == {
        "MAIN_BOARD": 2651,
        "SME": 584
    }


def test_no_duplicate_symbols():
    df = load_data()
    assert df["SYMBOL"].is_unique


def test_no_missing_listing_dates():
    df = load_data()
    assert df["DATE_OF_LISTING"].notna().all()


def test_no_missing_isins():
    df = load_data()
    assert df["ISIN_NUMBER"].notna().all()


def test_valid_market_segments():
    df = load_data()
    assert set(df["MARKET_SEGMENT"].unique()) == {
        "MAIN_BOARD",
        "SME"
    }
