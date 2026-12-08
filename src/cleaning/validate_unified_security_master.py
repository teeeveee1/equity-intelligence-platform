
import pandas as pd
from pathlib import Path

# Locate project directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Load unified dataset
file_path = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "unified_nse_security_master.csv"
)

df = pd.read_csv(file_path)

print("\n========== DATA QUALITY VALIDATION ==========")

# 1. Check total records
print("\nTotal records:")
print(len(df))

# 2. Check duplicate symbols
print("\nDuplicate symbols:")
print(df["SYMBOL"].duplicated().sum())

# 3. Check duplicate ISIN numbers
print("\nDuplicate ISIN numbers:")
print(df["ISIN_NUMBER"].duplicated().sum())

# 4. Check missing values
print("\nMissing values:")
print(df.isnull().sum())

# 5. Validate ISIN format
# Standard ISIN structure: 2 letters + 9 alphanumeric + 1 digit
isin_pattern = r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$"

valid_isin = (
    df["ISIN_NUMBER"]
    .astype("string")
    .str.strip()
    .str.upper()
    .str.match(isin_pattern, na=False)
)

print("\nInvalid ISIN formats:")
print((~valid_isin).sum())

# 6. Validate listing dates
df["DATE_OF_LISTING"] = pd.to_datetime(
    df["DATE_OF_LISTING"],
    errors="coerce"
)

print("\nInvalid or missing listing dates:")
print(df["DATE_OF_LISTING"].isna().sum())

# 7. Check future listing dates
today = pd.Timestamp.today().normalize()

future_dates = df["DATE_OF_LISTING"] > today

print("\nFuture listing dates:")
print(future_dates.sum())

# 8. Check market segment distribution
print("\nMarket segment distribution:")
print(df["MARKET_SEGMENT"].value_counts())

print("\n=============================================")
