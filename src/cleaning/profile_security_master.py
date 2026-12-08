import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

file_path = (
    PROJECT_ROOT
    / "data"
    / "reference"
    / "nse_equity_security_master.csv"
)

df = pd.read_csv(file_path, encoding="utf-8-sig")

# Remove accidental whitespace from column names
df.columns = df.columns.str.strip()

print("\n========== SECURITY MASTER PROFILE ==========")

# Count securities by series
print("\nSecurities by series:")
print(df["SERIES"].value_counts())

# Check unique symbols
print("\nUnique stock symbols:")
print(df["SYMBOL"].nunique())

# Check unique ISIN numbers
print("\nUnique ISIN numbers:")
print(df["ISIN NUMBER"].nunique())

# Display data types
print("\nColumn data types:")
print(df.dtypes)

# Check duplicate symbols
print("\nDuplicate symbols:")
print(df["SYMBOL"].duplicated().sum())

print("\n==============================================")
