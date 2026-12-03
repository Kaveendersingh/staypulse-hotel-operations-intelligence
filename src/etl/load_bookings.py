"""StayPulse - Guest and Booking ETL Pipeline."""

import os
import sys
from pathlib import Path
from datetime import datetime
from decimal import Decimal

import pandas as pd
from sqlalchemy import create_engine, text

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_generation.config import RAW_DATA_DIR

url = os.environ["DATABASE_URL"].replace(
    "postgresql://",
    "postgresql+psycopg://",
    1
)

engine = create_engine(url, pool_pre_ping=True)


def extract(table):
    df = pd.read_csv(RAW_DATA_DIR / f"{table}.csv")
    if df.empty:
        raise ValueError(f"{table} is empty")
    print(f"{table}: {len(df):,} records extracted")
    return df


def upsert(conn, df, table, keys):
    if df.duplicated(keys).any():
        raise ValueError(f"Duplicate keys in {table}")

    columns = df.columns.tolist()
    names = ", ".join(columns)
    values = ", ".join(f":{c}" for c in columns)
    conflict = ", ".join(keys)

    updates = ", ".join(
        f"{c} = EXCLUDED.{c}"
        for c in columns if c not in keys
    )

    query = text(f"""
        INSERT INTO staypulse.{table} ({names})
        VALUES ({values})
        ON CONFLICT ({conflict})
        DO UPDATE SET {updates}
    """)

    records = (
        df.astype(object)
        .where(pd.notna(df), None)
        .to_dict("records")
    )

    for start in range(0, len(records), 1000):
        conn.execute(query, records[start:start + 1000])

    print(f"{table}: {len(records):,} records processed")


def resolve_id(df, source, target, lookup):
    df = df.copy()
    df[target] = df[source].map(lookup)

    if df[target].isna().any():
        raise ValueError(f"Unmapped values in {source}")

    df[target] = df[target].astype(int)
    return df.drop(columns=[source])


def main():

    print("=" * 55)
    print("StayPulse - Booking ETL Pipeline")
    print("=" * 55)

    print("\nEXTRACT PHASE")

    guests = extract("guests")
    bookings = extract("bookings")
    items = extract("booking_items")
    nights = extract("booking_room_nights")

    print("\nTRANSFORM AND LOAD PHASE")

    with engine.begin() as conn:

        # 1. Load guests

        upsert(conn, guests, "guests", ["guest_code"])

        guest_master = pd.read_sql(
            "SELECT guest_id, guest_code FROM staypulse.guests",
            conn
        )

        guest_lookup = dict(zip(
            guest_master["guest_code"],
            guest_master["guest_id"]
        ))

        # 2. Resolve guest IDs and load bookings

        bookings = resolve_id(
            bookings,
            "guest_code",
            "guest_id",
            guest_lookup
        )

        for col in ["checkin_date", "checkout_date"]:
            bookings[col] = pd.to_datetime(
                bookings[col]
            ).dt.date

        for col in [
            "booking_created_at",
            "actual_checkin_at",
            "actual_checkout_at",
            "cancelled_at"
        ]:
            bookings[col] = bookings[col].map(
                lambda x: datetime.fromisoformat(str(x))
                if pd.notna(x) else None
            )

        for col in ["total_booking_value", "commission_rate"]:
            bookings[col] = bookings[col].map(
                lambda x: Decimal(str(x))
            )

        upsert(
            conn, bookings, "bookings",
            ["invoice_number"]
        )

        booking_master = pd.read_sql("""
            SELECT booking_id, invoice_number
            FROM staypulse.bookings
        """, conn)

        booking_lookup = dict(zip(
            booking_master["invoice_number"],
            booking_master["booking_id"]
        ))

        # 3. Load booking items

        items = resolve_id(
            items,
            "invoice_number",
            "booking_id",
            booking_lookup
        )

        upsert(
            conn, items, "booking_items",
            ["booking_id", "room_sequence"]
        )

        item_master = pd.read_sql("""
            SELECT
                b.invoice_number,
                i.room_sequence,
                i.booking_item_id
            FROM staypulse.booking_items i
            JOIN staypulse.bookings b
                ON i.booking_id = b.booking_id
        """, conn)

        # 4. Resolve booking item IDs

        nights = nights.merge(
            item_master,
            on=["invoice_number", "room_sequence"],
            how="left",
            validate="many_to_one"
        )

        if nights["booking_item_id"].isna().any():
            raise ValueError("Unmapped booking items")

        nights["booking_item_id"] = (
            nights["booking_item_id"].astype(int)
        )

        nights = nights.drop(
            columns=["invoice_number", "room_sequence"]
        )

        nights["stay_date"] = pd.to_datetime(
            nights["stay_date"]
        ).dt.date

        for col in [
            "nightly_rate",
            "discount_amount",
            "tax_amount"
        ]:
            nights[col] = nights[col].map(
                lambda x: Decimal(str(x))
            )

        # 5. Load daily room nights

        upsert(
            conn, nights, "booking_room_nights",
            ["booking_item_id", "stay_date"]
        )

        # 6. Revenue reconciliation

        mismatches = conn.execute(text("""
            SELECT COUNT(*)
            FROM (
                SELECT b.booking_id
                FROM staypulse.bookings b
                JOIN staypulse.booking_items i
                    ON b.booking_id = i.booking_id
                JOIN staypulse.booking_room_nights n
                    ON i.booking_item_id = n.booking_item_id
                GROUP BY b.booking_id, b.total_booking_value
                HAVING ABS(
                    b.total_booking_value
                    - SUM(n.total_night_amount)
                ) > 0.01
            ) AS mismatches
        """)).scalar_one()

        if mismatches:
            raise ValueError(
                f"Revenue reconciliation failed: {mismatches}"
            )

        print("\nRevenue reconciliation: PASSED")

    print("Database transaction committed successfully!")

    print("\nFINAL DATABASE SUMMARY")

    with engine.connect() as conn:
        for table in [
            "guests",
            "bookings",
            "booking_items",
            "booking_room_nights"
        ]:
            count = conn.execute(
                text(f"SELECT COUNT(*) FROM staypulse.{table}")
            ).scalar_one()

            print(f"{table}: {count:,}")

    print("\nBooking ETL completed successfully!")


if __name__ == "__main__":
    try:
        main()
    finally:
        engine.dispose()