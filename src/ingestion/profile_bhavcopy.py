
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MAIN_DIR = PROJECT_ROOT / "data/raw/bhavcopy/main_board"
SME_DIR = PROJECT_ROOT / "data/raw/bhavcopy/sme"

SECURITY_MASTER = (
    PROJECT_ROOT / "data/processed/unified_nse_security_master.csv"
)


def find_csv(folder):
    files = list(folder.glob("*.csv"))
    if not files:
        raise FileNotFoundError(f"No CSV found in {folder}")
    return files[0]


# Load the complete datasets
main_file = find_csv(MAIN_DIR)
sme_file = find_csv(SME_DIR)

main = pd.read_csv(main_file)
sme = pd.read_csv(sme_file)
master = pd.read_csv(SECURITY_MASTER)

# Standardise column names
master.columns = (
    master.columns
    .str.strip()
    .str.lower()
)

print("\nSecurity master columns:")
print(master.columns.tolist())

print("\n========== MAIN BOARD PROFILE ==========")
print("Total rows:", len(main))

print("\nInstrument type distribution:")
print(main["FinInstrmTp"].value_counts(dropna=False))

print("\nTrading series distribution:")
print(main["SctySrs"].value_counts(dropna=False))

print("\nUnique symbols:", main["TckrSymb"].nunique())
print("Unique ISINs:", main["ISIN"].nunique())

print("\nDuplicate ISINs:", main["ISIN"].duplicated().sum())

print("\n========== SME PROFILE ==========")
print("Total rows:", len(sme))

print("\nTrading series distribution:")
print(sme["SERIES"].value_counts(dropna=False))

print("\nUnique symbols:", sme["SYMBOL"].nunique())
print("Duplicate symbols:", sme["SYMBOL"].duplicated().sum())

print("\n========== SECURITY MASTER MATCHING ==========")

master_isins = set(master["isin_number"].dropna().astype(str))
master_symbols = set(master["symbol"].dropna().astype(str))

main_isins = set(main["ISIN"].dropna().astype(str))
sme_symbols = set(sme["SYMBOL"].dropna().astype(str))

print(
    "Main Board ISIN matches:",
    len(main_isins & master_isins),
    "out of",
    len(main_isins)
)

print(
    "SME symbol matches:",
    len(sme_symbols & master_symbols),
    "out of",
    len(sme_symbols)
)

print("\n========== PRICE DATA VALIDATION ==========")

for name, df, columns in [
    (
        "MAIN BOARD",
        main,
        ["OpnPric", "HghPric", "LwPric", "ClsPric"]
    ),
    (
        "SME",
        sme,
        ["OPEN_PRICE", "HIGH_PRICE", "LOW_PRICE", "CLOSE_PRICE"]
    )
]:
    print(f"\n{name}")

    for column in columns:
        print(
            column,
            "| missing:",
            df[column].isna().sum(),
            "| zero:",
            (df[column] == 0).sum()
        )

# --------------------------------------------------
# INVESTIGATE UNMATCHED RECORDS AND DUPLICATES
# --------------------------------------------------

print("\n========== UNMATCHED MAIN BOARD RECORDS ==========")

unmatched_main = main[
    ~main["ISIN"].astype(str).isin(master_isins)
]

print("Unmatched rows:", len(unmatched_main))

print(
    unmatched_main[
        ["ISIN", "TckrSymb", "SctySrs", "FinInstrmNm"]
    ].to_string(index=False)
)


print("\n========== UNMATCHED SME RECORDS ==========")

unmatched_sme = sme[
    ~sme["SYMBOL"].astype(str).isin(master_symbols)
]

print("Unmatched rows:", len(unmatched_sme))

print(
    unmatched_sme[
        ["SYMBOL", "SECURITY", "SERIES"]
    ].to_string(index=False)
)


print("\n========== DUPLICATE MAIN BOARD RECORDS ==========")

duplicate_isins = main[
    main["ISIN"].notna()
    & main["ISIN"].duplicated(keep=False)
]

print("Duplicate ISIN rows:", len(duplicate_isins))

print(
    duplicate_isins[
        ["ISIN", "TckrSymb", "SctySrs", "FinInstrmNm"]
    ].to_string(index=False)
)


duplicate_symbols = main[
    main["TckrSymb"].duplicated(keep=False)
]

print("\nDuplicate symbol rows:", len(duplicate_symbols))

print(
    duplicate_symbols[
        ["ISIN", "TckrSymb", "SctySrs", "FinInstrmNm"]
    ].to_string(index=False)
)


print("\n========== OHLC LOGIC VALIDATION ==========")

main_invalid = main[
    (main["HghPric"] < main[["OpnPric", "ClsPric", "LwPric"]].max(axis=1))
    | (main["LwPric"] > main[["OpnPric", "ClsPric", "HghPric"]].min(axis=1))
]

sme_invalid = sme[
    (sme["HIGH_PRICE"] < sme[["OPEN_PRICE", "CLOSE_PRICE", "LOW_PRICE"]].max(axis=1))
    | (sme["LOW_PRICE"] > sme[["OPEN_PRICE", "CLOSE_PRICE", "HIGH_PRICE"]].min(axis=1))
]

print("Main Board invalid OHLC rows:", len(main_invalid))
print("SME invalid OHLC rows:", len(sme_invalid))

print("\nBhavcopy profiling completed!")
