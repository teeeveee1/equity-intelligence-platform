
import pandas as pd
from pathlib import Path

# Locate project directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Define file paths
main_file = PROJECT_ROOT / "data" / "reference" / "nse_equity_security_master.csv"
sme_file = PROJECT_ROOT / "data" / "reference" / "nse_sme_security_master.csv"

# Load datasets
main_df = pd.read_csv(main_file, encoding="utf-8-sig")
sme_df = pd.read_csv(sme_file, encoding="utf-8-sig")

# Standardise column names
def standardise_columns(df):
    df.columns = (
        df.columns
        .str.strip()
        .str.upper()
        .str.replace(" ", "_")
    )
    return df

main_df = standardise_columns(main_df)
sme_df = standardise_columns(sme_df)

# Remove completely empty columns
main_df = main_df.dropna(axis=1, how="all")
sme_df = sme_df.dropna(axis=1, how="all")

# Compare symbols and ISINs
common_symbols = set(main_df["SYMBOL"]) & set(sme_df["SYMBOL"])
common_isins = set(main_df["ISIN_NUMBER"]) & set(sme_df["ISIN_NUMBER"])

print("\n========== SECURITY MASTER COMPARISON ==========")

print(f"\nMain-board records: {len(main_df)}")
print(f"SME records: {len(sme_df)}")

print(f"\nCombined source records: {len(main_df) + len(sme_df)}")

print(f"\nCommon symbols: {len(common_symbols)}")
print(sorted(common_symbols))

print(f"\nCommon ISINs: {len(common_isins)}")
print(sorted(common_isins))

print("\nMain-board columns:")
print(main_df.columns.tolist())

print("\nSME columns:")
print(sme_df.columns.tolist())

print("\n================================================")
