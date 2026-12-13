
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MAIN_BOARD_DIR = (
    PROJECT_ROOT / "data" / "raw" / "bhavcopy" / "main_board"
)

SME_DIR = (
    PROJECT_ROOT / "data" / "raw" / "bhavcopy" / "sme"
)


def inspect_csv(folder, dataset_name):
    csv_files = list(folder.glob("*.csv"))

    if not csv_files:
        print(f"\nNo CSV found in {folder}")
        return

    for file_path in csv_files:
        print(f"\n{'=' * 60}")
        print(f"{dataset_name}: {file_path.name}")
        print("=" * 60)

        try:
            df = pd.read_csv(file_path, nrows=5)

            print("\nCOLUMN NAMES:")
            print(df.columns.tolist())

            print("\nDATA TYPES:")
            print(df.dtypes)

            print("\nFIRST 5 ROWS:")
            print(df.to_string(index=False))

        except Exception as error:
            print(f"Could not inspect {file_path.name}")
            print(error)


inspect_csv(MAIN_BOARD_DIR, "MAIN BOARD")
inspect_csv(SME_DIR, "SME")

print("\nBhavcopy inspection completed!")
