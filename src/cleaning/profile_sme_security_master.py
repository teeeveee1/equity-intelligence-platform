
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

file_path = (
    PROJECT_ROOT
    / "data"
    / "reference"
    / "nse_sme_security_master.csv"
)

df = pd.read_csv(file_path, encoding="utf-8-sig")

# Standardise column names
df.columns = (
    df.columns
    .str.strip()
    .str.upper()
    .str.replace(" ", "_")
)

print("\n========== NSE SME SECURITY PROFILE ==========")

print("\nDataset dimensions:")
print(f"Rows: {df.shape[0]}")
print(f"Columns: {df.shape[1]}")

print("\nStandardised column names:")
print(df.columns.tolist())

print("\nSecurities by series:")
print(df["SERIES"].value_counts())

print("\nUnique symbols:")
print(df["SYMBOL"].nunique())

print("\nUnique ISIN numbers:")
print(df["ISIN_NUMBER"].nunique())

print("\nMissing values:")
print(df.isnull().sum())

print("\nDuplicate records:")
print(df.duplicated().sum())

print("\nUnnamed column preview:")
if "UNNAMED:_7" in df.columns:
    print(df["UNNAMED:_7"].head())

print("\n===============================================")
