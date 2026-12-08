import pandas as pd
from pathlib import Path

# Locate the project directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Locate the NSE security master CSV
file_path = (
    PROJECT_ROOT
    / "data"
    / "reference"
    / "nse_equity_security_master.csv"
)

# Check whether the file exists
if not file_path.exists():
    raise FileNotFoundError(f"File not found: {file_path}")

# Read the CSV
df = pd.read_csv(file_path, encoding="utf-8-sig")

# Display dataset information
print("\n========== NSE SECURITY MASTER ==========")

print("\nDataset dimensions:")
print(f"Rows: {df.shape[0]}")
print(f"Columns: {df.shape[1]}")

print("\nColumn names:")
print(df.columns.tolist())

print("\nFirst five records:")
print(df.head())

print("\nMissing values:")
print(df.isnull().sum())

print("\nDuplicate records:")
print(df.duplicated().sum())

print("\n==========================================")
