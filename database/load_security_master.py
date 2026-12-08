
import pandas as pd
from pathlib import Path
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os

# Locate project root
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Load environment variables
load_dotenv(PROJECT_ROOT / ".env")

# Database configuration
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")

DATABASE_URL = (
    f"postgresql+psycopg://{DB_USER}:{DB_PASSWORD}"
    f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# File location
CSV_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "unified_nse_security_master.csv"
)

# Read CSV
df = pd.read_csv(CSV_FILE)

# Convert date column
df["DATE_OF_LISTING"] = pd.to_datetime(
    df["DATE_OF_LISTING"],
    errors="raise"
).dt.date

# Convert missing values to None for SQL NULL
df = df.astype(object).where(pd.notna(df), None)

# Rename columns to match PostgreSQL table
df.columns = [column.lower() for column in df.columns]
df = df.rename(columns={
    "name_of_company": "company_name"
})

# Connect to PostgreSQL
engine = create_engine(DATABASE_URL)

try:
    with engine.begin() as connection:

        # Insert records
        for _, row in df.iterrows():
            connection.execute(
                text("""
                    INSERT INTO security_master (
                        symbol,
                        company_name,
                        series,
                        date_of_listing,
                        isin_number,
                        face_value,
                        paid_up_value,
                        market_lot,
                        market_segment
                    )
                    VALUES (
                        :symbol,
                        :company_name,
                        :series,
                        :date_of_listing,
                        :isin_number,
                        :face_value,
                        :paid_up_value,
                        :market_lot,
                        :market_segment
                    )
                """),
                row.to_dict()
            )

    print("Security master imported successfully!")
    print(f"Records imported: {len(df)}")

except Exception as error:
    print("Import failed!")
    print(error)

finally:
    engine.dispose()
