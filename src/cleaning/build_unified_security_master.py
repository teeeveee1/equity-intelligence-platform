
import pandas as pd
from pathlib import Path

# Locate project directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Source file paths
main_file = PROJECT_ROOT / "data" / "reference" / "nse_equity_security_master.csv"
sme_file = PROJECT_ROOT / "data" / "reference" / "nse_sme_security_master.csv"

# Load source datasets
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

    # Remove completely empty columns
    df = df.dropna(axis=1, how="all")

    return df


main_df = standardise_columns(main_df)
sme_df = standardise_columns(sme_df)


# Add market segment labels
main_df["MARKET_SEGMENT"] = "MAIN_BOARD"
sme_df["MARKET_SEGMENT"] = "SME"


# Align both datasets to a common schema
all_columns = sorted(set(main_df.columns) | set(sme_df.columns))

main_df = main_df.reindex(columns=all_columns)
sme_df = sme_df.reindex(columns=all_columns)


# Convert listing date into a date type
main_df["DATE_OF_LISTING"] = pd.to_datetime(
    main_df["DATE_OF_LISTING"],
     format="%d-%b-%Y",
    errors="coerce"
)

sme_df["DATE_OF_LISTING"] = pd.to_datetime(
    sme_df["DATE_OF_LISTING"],
    format="%d-%b-%y",
    errors="coerce"
)


# Combine datasets
unified_df = pd.concat(
    [main_df, sme_df],
    ignore_index=True
)


# Save unified dataset
output_file = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "unified_nse_security_master.csv"
)

unified_df.to_csv(output_file, index=False)


# Display results
print("\n========== UNIFIED NSE SECURITY MASTER ==========")

print(f"\nTotal records: {len(unified_df)}")

print("\nRecords by market segment:")
print(unified_df["MARKET_SEGMENT"].value_counts())

print("\nFinal columns:")
print(unified_df.columns.tolist())

print("\nMissing values:")
print(unified_df.isnull().sum())

print(f"\nDataset saved to: {output_file}")

print("\n==================================================")
