import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

file_path = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "unified_nse_security_master.csv"
)

df = pd.read_csv(file_path)

df["DATE_OF_LISTING"] = pd.to_datetime(
    df["DATE_OF_LISTING"],
    errors="coerce"
)

print("Earliest listing date:")
print(df["DATE_OF_LISTING"].min())

print("\nLatest listing date:")
print(df["DATE_OF_LISTING"].max())

print("\nSample main-board dates:")
print(
    df[df["MARKET_SEGMENT"] == "MAIN_BOARD"]
    [["SYMBOL", "DATE_OF_LISTING"]].head()
)

print("\nSample SME dates:")
print(
    df[df["MARKET_SEGMENT"] == "SME"]
    [["SYMBOL", "DATE_OF_LISTING"]].head()
)

# Check SME dates that Python interpreted as pre-2000
sme_df = df[df["MARKET_SEGMENT"] == "SME"]

print("\nEarliest SME listing date:")
print(sme_df["DATE_OF_LISTING"].min())

print("\nLatest SME listing date:")
print(sme_df["DATE_OF_LISTING"].max())

print("\nSME records dated before 2000:")
print(
    sme_df[sme_df["DATE_OF_LISTING"].dt.year < 2000]
    [["SYMBOL", "DATE_OF_LISTING"]]
)