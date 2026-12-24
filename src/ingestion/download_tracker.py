from pathlib import Path
from datetime import date
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

TRACKER_FILE = (
    ROOT
    / "data"
    / "processed"
    / "prices"
    / "download_tracker.csv"
)

COLUMNS = [
    "trade_date",
    "status",
    "filename",
    "attempted_at",
    "message"
]


def initialise_tracker():
    """Create the tracker if it does not already exist."""

    TRACKER_FILE.parent.mkdir(parents=True, exist_ok=True)

    if not TRACKER_FILE.exists():
        df = pd.DataFrame(columns=COLUMNS)
        df.to_csv(TRACKER_FILE, index=False)

    return TRACKER_FILE


def record_download(
    trade_date,
    status,
    filename=None,
    message=None
):
    """Append a status event for a trading date without losing its history."""

    initialise_tracker()

    df = pd.read_csv(TRACKER_FILE)

    record = {
        "trade_date": str(trade_date),
        "status": status,
        "filename": filename,
        "attempted_at": pd.Timestamp.now().isoformat(),
        "message": message
    }

    df = pd.concat(
        [df, pd.DataFrame([record])],
        ignore_index=True
    )

    df.to_csv(TRACKER_FILE, index=False)

    print(f"Tracker updated: {trade_date} -> {status}")


def get_download_status(trade_date):
    """Return the latest status recorded for a date."""

    initialise_tracker()

    df = pd.read_csv(TRACKER_FILE)

    matches = df[
        df["trade_date"].astype(str) == str(trade_date)
    ]

    if matches.empty:
        return None

    return matches.iloc[-1]["status"]


def get_pending_dates(start_date, end_date):
    """Return dates not yet recorded as successful or unavailable."""

    initialise_tracker()

    df = pd.read_csv(TRACKER_FILE)

    latest = df.drop_duplicates("trade_date", keep="last")

    completed = set(
        latest.loc[
            latest["status"].isin(["SUCCESS", "NO_DATA"]),
            "trade_date"
        ].astype(str)
    )

    pending = []

    current = pd.Timestamp(start_date)
    end = pd.Timestamp(end_date)

    while current <= end:
        date_string = current.strftime("%Y-%m-%d")

        if date_string not in completed:
            pending.append(date_string)

        current += pd.Timedelta(days=1)

    return pending


if __name__ == "__main__":

    initialise_tracker()

    print("Download tracker initialised.")
    print(f"Tracker location: {TRACKER_FILE}")

    record_download(
        date(2016, 12, 1),
        "SUCCESS",
        filename="cm01DEC2016bhav.csv.zip",
        message="Legacy format test successful"
    )

    record_download(
        date(2026, 12, 8),
        "SUCCESS",
        filename="BhavCopy_NSE_CM_0_0_0_20261208_F_0000.csv.zip",
        message="UDiFF format test successful"
    )

    print("\nRecorded statuses:")
    print("2016-12-01:", get_download_status("2016-12-01"))
    print("2026-12-08:", get_download_status("2026-12-08"))
