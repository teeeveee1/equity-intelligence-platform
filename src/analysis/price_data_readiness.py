from sqlalchemy import text
from database.connect_db import engine


def audit_price_data():

    print("\n========== PRICE DATA READINESS AUDIT ==========\n")

    with engine.connect() as connection:

        # 1. Overall dataset summary
        summary = connection.execute(text("""
            SELECT
                COUNT(*) AS total_records,
                COUNT(DISTINCT trade_date) AS trading_days,
                COUNT(DISTINCT symbol) AS unique_symbols,
                MIN(trade_date) AS earliest_date,
                MAX(trade_date) AS latest_date
            FROM daily_prices;
        """)).mappings().one()

        print("OVERALL SUMMARY")
        for key, value in summary.items():
            print(f"{key}: {value}")

        # 2. Records available per symbol
        symbol_summary = connection.execute(text("""
            SELECT
                symbol,
                source_segment,
                COUNT(*) AS records,
                MIN(trade_date) AS first_date,
                MAX(trade_date) AS last_date
            FROM daily_prices
            GROUP BY symbol, source_segment
            ORDER BY records DESC
            LIMIT 20;
        """)).mappings().all()

        print("\nTOP 20 SYMBOLS BY RECORD COUNT")
        for row in symbol_summary:
            print(dict(row))

        # 3. Missing values
        missing = connection.execute(text("""
            SELECT
                COUNT(*) FILTER (WHERE open IS NULL) AS missing_open,
                COUNT(*) FILTER (WHERE high IS NULL) AS missing_high,
                COUNT(*) FILTER (WHERE low IS NULL) AS missing_low,
                COUNT(*) FILTER (WHERE close IS NULL) AS missing_close,
                COUNT(*) FILTER (WHERE volume IS NULL) AS missing_volume,
                COUNT(*) FILTER (WHERE trade_date IS NULL) AS missing_dates
            FROM daily_prices;
        """)).mappings().one()

        print("\nMISSING DATA CHECK")
        for key, value in missing.items():
            print(f"{key}: {value}")

        # 4. Duplicate natural keys
        duplicates = connection.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT
                    trade_date,
                    source_segment,
                    symbol,
                    series
                FROM daily_prices
                GROUP BY
                    trade_date,
                    source_segment,
                    symbol,
                    series
                HAVING COUNT(*) > 1
            ) AS duplicate_records;
        """)).scalar_one()

        print(f"\nDUPLICATE RECORD GROUPS: {duplicates}")

    print("\n========== AUDIT COMPLETE ==========")


if __name__ == "__main__":
    audit_price_data()
