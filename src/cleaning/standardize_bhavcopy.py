
from pathlib import Path
import re
import pandas as pd

# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]

MAIN_BOARD_DIR = ROOT / "data/raw/bhavcopy/main_board"
SME_DIR = ROOT / "data/raw/bhavcopy/sme"

OUTPUT_DIR = ROOT / "data/processed/prices"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------
# STANDARD COLUMN STRUCTURE
# --------------------------------------------------

STANDARD_COLUMNS = [
    "trade_date",
    "symbol",
    "isin",
    "series",
    "open",
    "high",
    "low",
    "close",
    "previous_close",
    "volume",
    "turnover",
    "last_price",
    "total_trades",
    "source_segment",
    "instrument_type",
    "instrument_name",
    "source_file",
]

NUMERIC_COLUMNS = [
    "open",
    "high",
    "low",
    "close",
    "previous_close",
    "volume",
    "turnover",
    "last_price",
    "total_trades",
]


# --------------------------------------------------
# MAIN BOARD PROCESSING
# --------------------------------------------------

def process_main_board(file_path):

    df = pd.read_csv(file_path, low_memory=False)
    df.columns = df.columns.str.strip()

    # Detect newer UDiFF format
    if "TradDt" in df.columns:

        required_columns = [
            "TradDt", "ISIN", "TckrSymb", "SctySrs",
            "OpnPric", "HghPric", "LwPric", "ClsPric",
            "PrvsClsgPric", "TtlTradgVol", "TtlTrfVal",
            "FinInstrmTp", "FinInstrmNm"
        ]

        missing = set(required_columns) - set(df.columns)

        if missing:
            raise ValueError(
                f"Missing UDiFF columns in {file_path.name}: {missing}"
            )

        result = pd.DataFrame({
            "trade_date": pd.to_datetime(df["TradDt"], errors="coerce"),
            "symbol": df["TckrSymb"],
            "isin": df["ISIN"],
            "series": df["SctySrs"],
            "open": df["OpnPric"],
            "high": df["HghPric"],
            "low": df["LwPric"],
            "close": df["ClsPric"],
            "previous_close": df["PrvsClsgPric"],
            "volume": df["TtlTradgVol"],
            "turnover": df["TtlTrfVal"],
            "last_price": df["LastPric"] if "LastPric" in df else None,
            "total_trades": (
                df["TtlNbOfTxsExctd"]
                if "TtlNbOfTxsExctd" in df else None
            ),
            "source_segment": "MAIN_BOARD",
            "instrument_type": df["FinInstrmTp"],
            "instrument_name": df["FinInstrmNm"],
            "source_file": file_path.name,
        })

    # Detect older legacy format
    elif "TIMESTAMP" in df.columns:

        required_columns = [
            "SYMBOL", "SERIES", "OPEN", "HIGH", "LOW",
            "CLOSE", "LAST", "PREVCLOSE", "TOTTRDQTY",
            "TOTTRDVAL", "TIMESTAMP", "TOTALTRADES", "ISIN"
        ]

        missing = set(required_columns) - set(df.columns)

        if missing:
            raise ValueError(
                f"Missing legacy columns in {file_path.name}: {missing}"
            )

        result = pd.DataFrame({
            "trade_date": pd.to_datetime(
                df["TIMESTAMP"],
                # NSE legacy files use both 4-digit and 2-digit years.
                # `mixed` handles both without guessing based on filename.
                format="mixed",
                dayfirst=True,
                errors="coerce"
            ),
            "symbol": df["SYMBOL"],
            "isin": df["ISIN"],
            "series": df["SERIES"],
            "open": df["OPEN"],
            "high": df["HIGH"],
            "low": df["LOW"],
            "close": df["CLOSE"],
            "previous_close": df["PREVCLOSE"],
            "volume": df["TOTTRDQTY"],
            "turnover": df["TOTTRDVAL"],
            "last_price": df["LAST"],
            "total_trades": df["TOTALTRADES"],
            "source_segment": "MAIN_BOARD",
            "instrument_type": None,
            "instrument_name": None,
            "source_file": file_path.name,
        })

    else:
        raise ValueError(
            f"Unrecognised Main Board format: {file_path.name}"
        )

    return result


# --------------------------------------------------
# SME PROCESSING
# --------------------------------------------------

def get_sme_date(file_path):

    match = re.search(r"(\d{2})(\d{2})(\d{4})", file_path.stem)

    if not match:
        raise ValueError(
            f"Could not extract date from SME filename: {file_path.name}"
        )

    day, month, year = match.groups()

    return pd.to_datetime(
        f"{day}-{month}-{year}",
        format="%d-%m-%Y",
        errors="coerce"
    )


def process_sme(file_path):

    df = pd.read_csv(file_path, low_memory=False)
    df.columns = df.columns.str.strip()

    required_columns = [
        "SERIES", "SYMBOL", "SECURITY",
        "PREV_CL_PR", "OPEN_PRICE", "HIGH_PRICE",
        "LOW_PRICE", "CLOSE_PRICE", "NET_TRDVAL",
        "NET_TRDQTY"
    ]

    missing = set(required_columns) - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing SME columns in {file_path.name}: {missing}"
        )

    result = pd.DataFrame({
        "trade_date": get_sme_date(file_path),
        "symbol": df["SYMBOL"],
        "isin": None,
        "series": df["SERIES"],
        "open": df["OPEN_PRICE"],
        "high": df["HIGH_PRICE"],
        "low": df["LOW_PRICE"],
        "close": df["CLOSE_PRICE"],
        "previous_close": df["PREV_CL_PR"],
        "volume": df["NET_TRDQTY"],
        "turnover": df["NET_TRDVAL"],
        "last_price": None,
        "total_trades": None,
        "source_segment": "SME",
        "instrument_type": None,
        "instrument_name": df["SECURITY"],
        "source_file": file_path.name,
    })

    return result


# --------------------------------------------------
# STANDARDISATION
# --------------------------------------------------

def standardize_dataset(df):

    df = df[STANDARD_COLUMNS].copy()

    df["symbol"] = df["symbol"].astype("string").str.strip()
    df["isin"] = df["isin"].astype("string").str.strip()
    df["series"] = df["series"].astype("string").str.strip()

    for column in NUMERIC_COLUMNS:
        df[column] = pd.to_numeric(
            df[column].astype("string").str.replace(",", "", regex=False),
            errors="coerce"
        )

    df["trade_date"] = pd.to_datetime(
        df["trade_date"], errors="coerce"
    )

    return df


# --------------------------------------------------
# VALIDATION
# --------------------------------------------------

def validate_dataset(df):

    print("\n========== DATA VALIDATION ==========")

    print(f"Total records: {len(df)}")
    print(f"Missing dates: {df['trade_date'].isna().sum()}")
    print(f"Missing symbols: {df['symbol'].isna().sum()}")

    print("\nRecords by segment:")
    print(df["source_segment"].value_counts())

    invalid_ohlc = (
        (df["high"] < df[["open", "low", "close"]].max(axis=1))
        | (df["low"] > df[["open", "high", "close"]].min(axis=1))
    )

    print(f"\nInvalid OHLC records: {invalid_ohlc.sum()}")

    missing_series = df[df["series"].isna()]

    print("\nRecords with missing series:")

    if missing_series.empty:
        print("None")
    else:
        print(
            missing_series[
                ["symbol", "instrument_name", "source_segment"]
            ].to_string(index=False)
        )

    duplicate_key = [
        "trade_date", "source_segment", "symbol", "series"
    ]

    duplicates = df.duplicated(
        subset=duplicate_key, keep=False
    )

    print(f"Records involved in duplicate keys: {duplicates.sum()}")

    print("\nMissing values:")
    print(df.isna().sum())

    print("\n=====================================")


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

def main():

    print("Starting Bhavcopy standardisation...")

    datasets = []

    main_files = sorted(MAIN_BOARD_DIR.glob("*.csv"))
    sme_files = sorted(SME_DIR.glob("*.csv"))

    print(f"\nMain Board files found: {len(main_files)}")
    print(f"SME files found: {len(sme_files)}")

    for file_path in main_files:
        print(f"Processing Main Board: {file_path.name}")
        datasets.append(process_main_board(file_path))

    for file_path in sme_files:
        print(f"Processing SME: {file_path.name}")
        datasets.append(process_sme(file_path))

    if not datasets:
        raise RuntimeError("No Bhavcopy CSV files found.")

    combined = pd.concat(datasets, ignore_index=True)

    combined = standardize_dataset(combined)

    validate_dataset(combined)

    output_file = OUTPUT_DIR / "standardized_daily_prices.csv"

    combined.to_csv(output_file, index=False)

    print("\nStandardisation completed!")
    print(f"Output saved to: {output_file}")
    print(f"Final records: {len(combined)}")


if __name__ == "__main__":
    main()
