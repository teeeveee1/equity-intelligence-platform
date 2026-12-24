
from pathlib import Path
from datetime import date, timedelta
import csv


ROOT = Path(__file__).resolve().parents[2]

HOLIDAY_FILE = (
    ROOT / "data" / "reference" / "nse_trading_holidays.csv"
)

SPECIAL_SESSION_FILE = (
    ROOT / "data" / "reference" / "nse_special_trading_sessions.csv"
)

START_DATE = date(2016, 12, 1)
END_DATE = min(date(2026, 12, 31), date.today())

def load_holidays():

    if not HOLIDAY_FILE.exists():
        raise FileNotFoundError(
            f"Holiday file not found: {HOLIDAY_FILE}"
        )

    holidays = {}

    with open(HOLIDAY_FILE, "r", encoding="utf-8-sig") as file:

        reader = csv.DictReader(file)

        required_columns = {
            "date", "holiday_name", "source_year"
        }

        if not required_columns.issubset(reader.fieldnames or []):
            raise ValueError("Holiday CSV has incorrect columns.")

        for row in reader:

            holiday_date = date.fromisoformat(row["date"])

            holidays[holiday_date] = row["holiday_name"]

    if not holidays:
        raise ValueError(
            "Holiday CSV is empty. Add verified NSE holidays first."
        )

    return holidays


def load_special_sessions():

    if not SPECIAL_SESSION_FILE.exists():
        raise FileNotFoundError(
            f"Special trading session file not found: {SPECIAL_SESSION_FILE}"
        )

    sessions = set()

    with open(SPECIAL_SESSION_FILE, "r", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        required_columns = {"date", "session_name", "source_year"}

        if not required_columns.issubset(reader.fieldnames or []):
            raise ValueError("Special trading session CSV has incorrect columns.")

        for row in reader:
            sessions.add(date.fromisoformat(row["date"]))

    return sessions


def generate_trading_dates(start_date, end_date, holidays, special_sessions=None):

    trading_dates = []
    special_sessions = special_sessions or set()

    current_date = start_date

    while current_date <= end_date:

        is_weekday = current_date.weekday() < 5
        is_holiday = current_date in holidays

        if (is_weekday and not is_holiday) or current_date in special_sessions:
            trading_dates.append(current_date)

        current_date += timedelta(days=1)

    return trading_dates


def main():

    holidays = load_holidays()
    special_sessions = load_special_sessions()

    trading_dates = generate_trading_dates(
        START_DATE,
        END_DATE,
        holidays,
        special_sessions
    )

    print("\n========== TRADING CALENDAR ==========")

    print(f"Start date: {START_DATE}")
    print(f"End date: {END_DATE}")
    print(f"Holiday entries loaded: {len(holidays)}")
    print(f"Special trading sessions loaded: {len(special_sessions)}")
    print(f"Candidate trading dates: {len(trading_dates)}")

    print("\nFirst 10 dates:")
    for trading_date in trading_dates[:10]:
        print(trading_date)

    print("\nLast 10 dates:")
    for trading_date in trading_dates[-10:]:
        print(trading_date)

    print("\n======================================")


if __name__ == "__main__":
    main()
