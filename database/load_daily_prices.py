
from pathlib import Path
import pandas as pd
from sqlalchemy import text

from database.connect_db import engine


ROOT = Path(__file__).resolve().parents[1]
CSV_FILE = ROOT / "data/processed/prices/standardized_daily_prices.csv"

BATCH_SIZE = 500

INTEGER_COLUMNS = ["volume", "total_trades"]

INSERT_QUERY = text("""
    INSERT INTO daily_prices (
        trade_date,
        symbol,
        isin,
        series,
        open,
        high,
        low,
        close,
        previous_close,
        volume,
        turnover,
        last_price,
        total_trades,
        source_segment,
        instrument_type,
        instrument_name,
        source_file
    )
    VALUES (
        :trade_date,
        :symbol,
        :isin,
        :series,
        :open,
        :high,
        :low,
        :close,
        :previous_close,
        :volume,
        :turnover,
        :last_price,
        :total_trades,
        :source_segment,
        :instrument_type,
        :instrument_name,
        :source_file
    )
    ON CONFLICT (
        trade_date,
        source_segment,
        symbol,
        series
    )
    DO NOTHING;
""")


def clean_records(df):

    records = df.to_dict(orient="records")
    cleaned_records = []

    for record in records:

        cleaned = {}

        for column, value in record.items():

            # Convert all missing values to actual None
            if pd.isna(value):
                cleaned[column] = None

            # Convert integer columns safely
            elif column in INTEGER_COLUMNS:
                cleaned[column] = int(value)

            else:
                cleaned[column] = value

        cleaned_records.append(cleaned)

    return cleaned_records


def load_daily_prices():

    print("Starting daily prices database load...")

    if not CSV_FILE.exists():
        raise FileNotFoundError(
            f"Standardized CSV not found: {CSV_FILE}"
        )

    df = pd.read_csv(CSV_FILE)

    print(f"CSV records found: {len(df)}")

    records = clean_records(df)

    inserted_count = 0

    with engine.begin() as connection:

        for start in range(0, len(records), BATCH_SIZE):

            batch = records[start:start + BATCH_SIZE]

            result = connection.execute(
                INSERT_QUERY,
                batch
            )

            inserted_count += result.rowcount

            print(
                f"Processed {min(start + BATCH_SIZE, len(records))}"
                f"/{len(records)} records..."
            )

    skipped_count = len(records) - inserted_count

    print("\n========== LOAD REPORT ==========")
    print(f"CSV records: {len(records)}")
    print(f"Inserted records: {inserted_count}")
    print(f"Skipped duplicates: {skipped_count}")
    print("Database load completed!")
    print("================================")


if __name__ == "__main__":
    load_daily_prices()
