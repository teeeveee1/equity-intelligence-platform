
import pandas as pd
from pathlib import Path
from datetime import date
from zipfile import ZipFile, BadZipFile, is_zipfile
import argparse
import requests
import time

from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.ingestion.download_tracker import (
    record_download,
    get_download_status
)

from src.ingestion.trading_calendar import (
    generate_trading_dates,
    load_holidays,
    load_special_sessions,
    START_DATE,
    END_DATE
)


ROOT = Path(__file__).resolve().parents[2]

MAIN_BOARD_DIR = (
    ROOT / "data" / "raw" / "bhavcopy" / "main_board"
)

LEGACY_CUTOFF = date(2024, 7, 8)

BASE_URL = "https://nsearchives.nseindia.com"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
    "Referer": "https://www.nseindia.com/all-reports"
}


def create_session():

    session = requests.Session()

    retry = Retry(
        total=4,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"]
    )

    adapter = HTTPAdapter(max_retries=retry)

    session.mount("https://", adapter)
    session.headers.update(HEADERS)

    return session


def get_download_url(trade_date):

    if trade_date < LEGACY_CUTOFF:

        day = trade_date.strftime("%d")
        month = trade_date.strftime("%b").upper()
        year = trade_date.strftime("%Y")

        filename = f"cm{day}{month}{year}bhav.csv.zip"

        return (
            f"{BASE_URL}/content/historical/EQUITIES/"
            f"{year}/{month}/{filename}"
        )

    filename = (
        "BhavCopy_NSE_CM_0_0_0_"
        f"{trade_date.strftime('%Y%m%d')}_F_0000.csv.zip"
    )

    return f"{BASE_URL}/content/cm/{filename}"


class InvalidExistingCSVError(ValueError):
    """An existing extracted CSV failed validation and must be preserved."""


class InvalidExistingArchiveError(ValueError):
    """An existing archive failed validation and must be preserved."""


def validate_csv(csv_path, expected_date):
    """
    Validate the downloaded CSV structure and trading date.
    Supports legacy and UDiFF formats.
    """

    try:

        df = pd.read_csv(csv_path, nrows=5)

        if df.empty:
            return False, "CSV is empty."

        if "TradDt" in df.columns:
            date_column = "TradDt"
            file_format = "UDiFF"

        elif "TIMESTAMP" in df.columns:
            date_column = "TIMESTAMP"
            file_format = "LEGACY"

        else:
            return False, "Unrecognised NSE CSV format."

        dates = pd.read_csv(
            csv_path,
            usecols=[date_column]
        )

        if dates.empty:
            return False, "CSV contains no records."

        if file_format == "UDiFF":

            actual_dates = pd.to_datetime(
                dates[date_column],
                format="%Y-%m-%d",
                errors="coerce"
            ).dt.date

        else:

            date_values = dates[date_column].astype("string").str.strip()
            actual_dates = pd.to_datetime(
                date_values,
                format="%d-%b-%Y",
                errors="coerce"
            )

            short_years = actual_dates.isna()
            if short_years.any():
                actual_dates.loc[short_years] = pd.to_datetime(
                    date_values.loc[short_years],
                    format="%d-%b-%y",
                    errors="coerce"
                )

            actual_dates = actual_dates.dt.date

        if actual_dates.isna().any():
            return False, "Invalid or missing trading dates found."

        unique_dates = set(actual_dates)

        if unique_dates != {expected_date}:

            return False, (
                f"Date mismatch. Expected {expected_date}, "
                f"found {unique_dates}"
            )

        print(
            f"CSV validation passed: {file_format}, "
            f"{len(dates)} records, date {expected_date}"
        )

        return True, "Validation successful."

    except Exception as error:

        return False, str(error)


def extract_csv(zip_path, expected_date):

    with ZipFile(zip_path, "r") as archive:

        csv_files = [
            name for name in archive.namelist()
            if name.lower().endswith(".csv")
            and not name.startswith("__MACOSX/")
        ]

        if not csv_files:
            raise ValueError("No CSV found inside ZIP.")

        if len(csv_files) != 1:

            raise ValueError(
                f"Expected one CSV, found {len(csv_files)}."
            )

        csv_name = csv_files[0]

        output_path = MAIN_BOARD_DIR / Path(csv_name).name

        # Preserve an existing extracted CSV. Validate it in place and stop
        # if it is invalid; never silently replace existing raw data.
        if output_path.exists():
            valid, message = validate_csv(output_path, expected_date)
            if not valid:
                raise InvalidExistingCSVError(
                    f"Existing extracted CSV is invalid: {output_path.name}: {message}"
                )
            print(
                f"Existing extracted CSV validated; preserved: {output_path.name}"
            )
            return output_path

        temp_csv = output_path.with_suffix(".csv.part")

        try:

            with archive.open(csv_name) as source:
                temp_csv.write_bytes(source.read())

            valid, message = validate_csv(
                temp_csv,
                expected_date
            )

            if not valid:
                raise InvalidExistingArchiveError(
                    f"Archive CSV is invalid: {Path(zip_path).name}: {message}"
                )

            temp_csv.replace(output_path)

            print(f"Extracted and validated: {output_path.name}")

        finally:

            temp_csv.unlink(missing_ok=True)


def download_bhavcopy(trade_date, session, force=False):

    MAIN_BOARD_DIR.mkdir(parents=True, exist_ok=True)

    url = get_download_url(trade_date)

    zip_name = url.rsplit("/", 1)[-1]

    zip_path = MAIN_BOARD_DIR / zip_name

    temp_path = MAIN_BOARD_DIR / f"{zip_name}.part"

    print(f"\nDate: {trade_date}")

    if zip_path.exists() and not is_zipfile(zip_path):
        raise InvalidExistingArchiveError(
            f"Existing ZIP is invalid and was preserved: {zip_path.name}"
        )

    if force and zip_path.exists():
        try:
            extract_csv(zip_path, trade_date)
        except (BadZipFile, OSError, ValueError) as error:
            raise InvalidExistingArchiveError(
                f"Existing ZIP was preserved because validation failed: {error}"
            ) from error

        record_download(
            trade_date,
            "SUCCESS",
            zip_name,
            "Existing archive validated and preserved; force did not replace raw data."
        )
        return "SUCCESS"

    # Check tracker status and validate previous downloads.
    if not force:

        status = get_download_status(trade_date)

        if status == "NO_DATA":

            print("Already recorded as NO_DATA. Skipping.")

            return "NO_DATA"

        if status == "SUCCESS":

            if zip_path.exists() and is_zipfile(zip_path):

                print("Checking previously downloaded ZIP.")

                try:

                    extract_csv(zip_path, trade_date)

                    print(
                        "Existing download validated. "
                        "Skipping download."
                    )

                    return "SUCCESS"

                except (BadZipFile, OSError, ValueError) as error:

                    print(f"Existing download is invalid: {error}")

                    if isinstance(
                        error,
                        (InvalidExistingCSVError, InvalidExistingArchiveError)
                    ):
                        raise

            print(
                "Previous download is missing or invalid. "
                "Re-downloading."
            )

            force = True

    # Validate an existing ZIP if it is not already being replaced.
    if zip_path.exists() and not force:

        print("ZIP already exists. Validating existing file.")

        if not is_zipfile(zip_path):
            raise InvalidExistingArchiveError(
                f"Existing ZIP is invalid and was preserved: {zip_path.name}"
            )

    # Download the archive when required.
    if not zip_path.exists() or force:

        print(f"Downloading: {zip_name}")

        try:

            # Keep archive requests sequential and paced conservatively.
            time.sleep(1)
            response = session.get(url, timeout=60)

            if response.status_code == 404:

                message = (
                    "Unexpected HTTP 404 for a date generated as a trading date; "
                    "leaving it FAILED for review and resume."
                )
                print(message)

                record_download(
                    trade_date,
                    "FAILED",
                    zip_name,
                    message
                )

                return "FAILED"

            response.raise_for_status()

            temp_path.write_bytes(response.content)

            if not is_zipfile(temp_path):

                raise ValueError(
                    "Downloaded response is not a valid ZIP."
                )

            with ZipFile(temp_path, "r") as archive:

                csv_files = [
                    name for name in archive.namelist()
                    if name.lower().endswith(".csv")
                    and not name.startswith("__MACOSX/")
                ]

                if not csv_files:

                    raise ValueError(
                        "ZIP contains no CSV files."
                    )

            temp_path.replace(zip_path)

            print(f"Downloaded: {zip_name}")

        except (
            requests.RequestException,
            BadZipFile,
            OSError,
            ValueError
        ) as error:

            temp_path.unlink(missing_ok=True)

            print(f"Download failed: {error}")

            record_download(
                trade_date,
                "FAILED",
                zip_name,
                str(error)
            )

            return "FAILED"

    # Extract and validate the archive.
    try:

        extract_csv(zip_path, trade_date)

        record_download(
            trade_date,
            "SUCCESS",
            zip_name,
            "Download and extraction completed."
        )

        return "SUCCESS"

    except (BadZipFile, OSError, ValueError) as error:

        print(f"Extraction failed: {error}")

        record_download(
            trade_date,
            "FAILED",
            zip_name,
            str(error)
        )

        if isinstance(
            error,
            (InvalidExistingCSVError, InvalidExistingArchiveError)
        ):
            raise

        return "FAILED"


def parse_date(value):

    try:

        return date.fromisoformat(value)

    except ValueError:

        raise argparse.ArgumentTypeError(
            "Date must use YYYY-MM-DD format."
        )


def main():

    parser = argparse.ArgumentParser(
        description="NSE historical Bhavcopy downloader"
    )

    parser.add_argument(
        "--start",
        type=parse_date,
        default=START_DATE
    )

    parser.add_argument(
        "--end",
        type=parse_date,
        default=END_DATE
    )

    parser.add_argument(
        "--dry-run",
        action="store_true"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None
    )

    parser.add_argument(
        "--force",
        action="store_true"
    )

    args = parser.parse_args()

    if args.end > date.today():

        parser.error(
            "End date cannot be in the future."
        )

    if args.start > args.end:

        parser.error(
            "Start date cannot be after end date."
        )

    if args.limit is not None and args.limit <= 0:

        parser.error(
            "Limit must be greater than zero."
        )

    holidays = load_holidays()
    special_sessions = load_special_sessions()

    trading_dates = generate_trading_dates(
        args.start,
        args.end,
        holidays,
        special_sessions
    )

    if args.limit:

        trading_dates = trading_dates[:args.limit]

    print("\n========== ACQUISITION PLAN ==========")

    print(f"Start: {args.start}")
    print(f"End: {args.end}")

    print(
        f"Candidate trading dates: {len(trading_dates)}"
    )

    if not trading_dates:

        print("No candidate dates found.")

        return

    if args.dry_run:

        print("\nDRY RUN — no files will be downloaded.")

        for trading_date in trading_dates[:20]:

            print(trading_date)

        if len(trading_dates) > 20:

            print(
                f"... and {len(trading_dates) - 20} more dates."
            )

        return

    session = create_session()

    results = {
        "SUCCESS": 0,
        "NO_DATA": 0,
        "FAILED": 0
    }

    print("\n========== DOWNLOAD STARTED ==========")

    try:

        for index, trading_date in enumerate(
            trading_dates,
            start=1
        ):

            print(
                f"\nProgress: {index}/{len(trading_dates)}"
            )

            status = download_bhavcopy(
                trading_date,
                session,
                force=args.force
            )

            results[status] += 1

    finally:

        session.close()

    print("\n========== ACQUISITION REPORT ==========")

    print(f"Successful: {results['SUCCESS']}")
    print(f"No data: {results['NO_DATA']}")
    print(f"Failed: {results['FAILED']}")

    print("========================================")


if __name__ == "__main__":

    main()
