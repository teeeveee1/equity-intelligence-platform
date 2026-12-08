
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

# Locate project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Load environment variables
load_dotenv(PROJECT_ROOT / ".env")

# Database configuration
DATABASE_URL = (
    f"postgresql+psycopg://"
    f"{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}"
    f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}"
    f"/{os.getenv('DB_NAME')}"
)

# Connect to PostgreSQL
engine = create_engine(DATABASE_URL)

try:
    # Load security master data
    df = pd.read_sql(
        "SELECT * FROM public.security_master",
        engine
    )

    print("\n========== NSE SECURITY MASTER EDA ==========")

    # 1. Dataset overview
    print("\n1. DATASET OVERVIEW")
    print(f"Total records: {len(df)}")
    print(f"Total columns: {len(df.columns)}")

    # 2. Market segment distribution
    print("\n2. MARKET SEGMENT DISTRIBUTION")
    print(df["market_segment"].value_counts())

    # 3. Trading series distribution
    print("\n3. TRADING SERIES DISTRIBUTION")
    print(df["series"].value_counts())

    # 4. Listings by year
    df["listing_year"] = pd.to_datetime(
        df["date_of_listing"]
    ).dt.year

    print("\n4. LISTINGS BY YEAR")
    print(
        df.groupby("listing_year")
        .size()
        .sort_index()
        .to_string()
    )

    # 5. Missing values
    print("\n5. MISSING VALUES")
    print(df.isnull().sum())

    # 6. Unique companies and securities
    print("\n6. UNIQUENESS")
    print(f"Unique symbols: {df['symbol'].nunique()}")
    print(f"Unique ISINs: {df['isin_number'].nunique()}")

    # 7. Listing date range
    print("\n7. LISTING DATE RANGE")
    print(f"Earliest: {df['date_of_listing'].min()}")
    print(f"Latest: {df['date_of_listing'].max()}")

    # 8. Descriptive statistics
    print("\n8. NUMERICAL SUMMARY")
    print(df[["face_value", "paid_up_value", "market_lot"]].describe())

    # Save analytical dataset
    output_file = (
        PROJECT_ROOT
        / "data"
        / "processed"
        / "security_master_eda.csv"
    )

    df.to_csv(output_file, index=False)

    print(f"\nEDA dataset saved to: {output_file}")
    print("\n=============================================")

except Exception as error:
    print("EDA failed!")
    print(error)

finally:
    engine.dispose()
