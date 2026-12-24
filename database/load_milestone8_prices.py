"""Idempotently load the complete standardized Milestone 8 dataset in bounded batches."""
from __future__ import annotations

from pathlib import Path
import pandas as pd
from sqlalchemy import text

from database.connect_db import engine

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "data/processed/market/by_source"
BATCH_SIZE = 5000

INSERT = text("""
INSERT INTO daily_prices (
 trade_date, symbol, isin, series, open, high, low, close, previous_close,
 volume, turnover, last_price, total_trades, source_segment, instrument_type,
 instrument_name, source_file
) VALUES (
 :trade_date, :symbol, :isin, :series, :open, :high, :low, :close, :previous_close,
 :volume, :turnover, :last_price, :total_trades, :source_segment, :instrument_type,
 :instrument_name, :source_file
)
ON CONFLICT (trade_date, source_segment, symbol, series) DO NOTHING
""")

INTEGER = {"volume", "total_trades"}


def records(frame: pd.DataFrame) -> list[dict]:
    output = []
    for row in frame.to_dict(orient="records"):
        cleaned = {}
        for key, value in row.items():
            if pd.isna(value):
                cleaned[key] = None
            elif key in INTEGER:
                cleaned[key] = int(value)
            else:
                cleaned[key] = value
        output.append(cleaned)
    return output


def load() -> dict:
    files = sorted(SOURCE_DIR.glob("*.standardized.csv"))
    if not files:
        raise FileNotFoundError(f"No Milestone 8 outputs found under {SOURCE_DIR}")
    seen = inserted = 0
    batch: list[dict] = []
    for number, file in enumerate(files, 1):
        for frame in pd.read_csv(file, chunksize=BATCH_SIZE, parse_dates=["trade_date"]):
            batch.extend(records(frame))
            seen += len(frame)
            if len(batch) >= BATCH_SIZE:
                with engine.begin() as connection:
                    result = connection.execute(INSERT, batch)
                    inserted += max(result.rowcount, 0)
                batch.clear()
        if number % 100 == 0:
            print(f"files={number}/{len(files)} rows_read={seen:,} inserted={inserted:,}", flush=True)
    if batch:
        with engine.begin() as connection:
            result = connection.execute(INSERT, batch)
            inserted += max(result.rowcount, 0)
    report = {"files": len(files), "rows_read": seen, "inserted": inserted, "skipped_conflicts": seen - inserted, "table": "public.daily_prices", "schema_changed": False}
    print(report, flush=True)
    return report


if __name__ == "__main__":
    load()
    engine.dispose()
