
"""
StayPulse V2 - Guest and Booking ETL Pipeline.

Features:
- Development database endpoint protection
- CSV record count validation
- Controlled transactional cleanup
- Batch loading
- Foreign key resolution
- Revenue reconciliation
- Occupancy reconciliation
- Automatic transaction rollback on failure
"""

import os
import sys
from pathlib import Path
from datetime import datetime
from decimal import Decimal

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


# =====================================================
# 1. PROJECT CONFIGURATION
# =====================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_generation.config import PROJECT_ROOT

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw_v2"

EXPECTED_HOST = (
    "ep-fancy-frog-bionxizr.c-5."
    "ap-southeast-1.aws.neon.tech"
)

EXPECTED_COUNTS = {
    "guests": 53431,
    "bookings": 71196,
    "booking_items": 83614,
    "booking_room_nights": 302681
}

EXPECTED_OCCUPIED_NIGHTS = 251373

BATCH_SIZE = 1000


# =====================================================
# 2. SAFE DATABASE CONNECTION
# =====================================================

database_url = os.getenv("DATABASE_URL_V2")

if not database_url:
    raise RuntimeError(
        "DATABASE_URL_V2 is not configured."
    )

url = make_url(database_url)

if url.host != EXPECTED_HOST:
    raise RuntimeError(
        "Unsafe database endpoint. ETL stopped."
    )

if url.database != "staypulse_db":
    raise RuntimeError(
        "Incorrect database name. ETL stopped."
    )

engine = create_engine(
    url.set(drivername="postgresql+psycopg"),
    pool_pre_ping=True
)


# =====================================================
# 3. EXTRACT CSV DATA
# =====================================================

def extract(table):

    path = RAW_DATA_DIR / f"{table}.csv"

    if not path.exists():
        raise FileNotFoundError(
            f"Required CSV file missing: {path}"
        )

    df = pd.read_csv(path)

    if df.empty:
        raise ValueError(
            f"{table} is empty."
        )

    expected = EXPECTED_COUNTS[table]

    if len(df) != expected:
        raise ValueError(
            f"{table}: expected {expected:,} records, "
            f"found {len(df):,}"
        )

    print(
        f"{table}: {len(df):,} records extracted"
    )

    return df


# =====================================================
# 4. BATCH UPSERT
# =====================================================

def upsert(conn, df, table, keys):

    if df.duplicated(keys).any():
        raise ValueError(
            f"Duplicate keys in {table}"
        )

    columns = df.columns.tolist()

    names = ", ".join(columns)

    values = ", ".join(
        f":{column}" for column in columns
    )

    conflict = ", ".join(keys)

    updates = ", ".join(
        f"{column} = EXCLUDED.{column}"
        for column in columns
        if column not in keys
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

    total = len(records)

    for start in range(0, total, BATCH_SIZE):

        batch = records[
            start:start + BATCH_SIZE
        ]

        conn.execute(query, batch)

        processed = min(
            start + BATCH_SIZE, total
        )

        if processed % 10000 == 0 or processed == total:

            print(
                f"{table}: "
                f"{processed:,}/{total:,} "
                "records processed",
                flush=True
            )


# =====================================================
# 5. FOREIGN KEY RESOLUTION
# =====================================================

def resolve_id(df, source, target, lookup):

    df = df.copy()

    df[target] = df[source].map(lookup)

    if df[target].isna().any():

        missing = df.loc[
            df[target].isna(), source
        ].unique()[:10]

        raise ValueError(
            f"Unmapped values in {source}: {missing}"
        )

    df[target] = df[target].astype(int)

    return df.drop(columns=[source])


# =====================================================
# 6. CSV PRE-LOAD VALIDATION
# =====================================================

def validate_csv_data(
    guests, bookings, items, nights
):

    print("\nCSV DATA VALIDATION")

    assert guests["guest_code"].is_unique, (
        "Duplicate guest codes."
    )

    assert bookings["invoice_number"].is_unique, (
        "Duplicate invoice numbers."
    )

    assert not items.duplicated([
        "invoice_number",
        "room_sequence"
    ]).any(), "Duplicate booking items."

    assert not nights.duplicated([
        "invoice_number",
        "room_sequence",
        "stay_date"
    ]).any(), "Duplicate room nights."

    assert bookings["guest_code"].isin(
        guests["guest_code"]
    ).all(), "Invalid guest references."

    assert items["invoice_number"].isin(
        bookings["invoice_number"]
    ).all(), "Invalid booking references."

    item_keys = pd.MultiIndex.from_frame(
        items[["invoice_number", "room_sequence"]]
    )

    night_keys = pd.MultiIndex.from_frame(
        nights[["invoice_number", "room_sequence"]]
    )

    assert night_keys.isin(item_keys).all(), (
        "Invalid room night references."
    )

    checkin = pd.to_datetime(
        bookings["checkin_date"]
    )

    checkout = pd.to_datetime(
        bookings["checkout_date"]
    )

    assert (checkout > checkin).all(), (
        "Invalid booking dates."
    )

    for column in ["is_booked", "is_occupied"]:

        values = (
            nights[column]
            .astype(str)
            .str.strip()
            .str.lower()
        )

        if not values.isin(["true", "false"]).all():
            raise ValueError(
                f"Invalid boolean values in {column}"
            )

        nights[column] = values.eq("true")

    occupied = int(
        nights["is_occupied"].sum()
    )

    assert occupied == EXPECTED_OCCUPIED_NIGHTS, (
        f"Occupied room night mismatch: {occupied}"
    )

    assert not (
        nights["is_occupied"]
        & ~nights["is_booked"]
    ).any(), "Occupied but unbooked room nights."

    print("CSV record counts: PASSED")
    print("Duplicate validation: PASSED")
    print("Foreign key validation: PASSED")
    print("Booking date validation: PASSED")
    print("Occupied room nights: PASSED")


# =====================================================
# 7. DATABASE SCHEMA VALIDATION
# =====================================================

def validate_schema(conn, dataset):

    print("\nDATABASE SCHEMA VALIDATION")

    for table, df in dataset.items():

        db_columns = pd.read_sql(
            text("""
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = 'staypulse'
                AND table_name = :table
            """),
            conn,
            params={"table": table}
        )

        available = set(
            db_columns["column_name"]
        )

        incoming = set(df.columns)

        if table == "bookings":

            incoming.discard("guest_code")
            incoming.add("guest_id")

        elif table == "booking_items":

            incoming.discard("invoice_number")
            incoming.add("booking_id")

        elif table == "booking_room_nights":

            incoming.discard("invoice_number")
            incoming.discard("room_sequence")
            incoming.add("booking_item_id")

        missing = incoming - available

        if missing:

            raise RuntimeError(
                f"Schema mismatch in {table}: "
                f"{sorted(missing)}"
            )

        print(f"{table}: PASSED")


# =====================================================
# 8. CONTROLLED TRANSACTIONAL CLEANUP
# =====================================================

def cleanup_transactional_data(conn):

    tables = [
        "guest_conversations",
        "guest_communications",
        "smart_lock_events",
        "operations_cases",
        "review_rca",
        "review_issues",
        "reviews",
        "checkin_events",
        "payments",
        "ancillary_revenue",
        "booking_room_nights",
        "booking_items",
        "bookings",
        "guests"
    ]

    print("\nEXISTING TRANSACTIONAL DATA")

    for table in tables:

        count = conn.execute(
            text(
                f"SELECT COUNT(*) "
                f"FROM staypulse.{table}"
            )
        ).scalar_one()

        print(f"{table}: {count:,}")

    qualified_tables = ", ".join(
        f"staypulse.{table}"
        for table in tables
    )

    conn.execute(text(
        f"TRUNCATE TABLE {qualified_tables} "
        "RESTART IDENTITY RESTRICT"
    ))

    print("\nTransactional cleanup completed.")
    print("Master and reference data preserved.")


# =====================================================
# 9. DATABASE RECONCILIATION
# =====================================================

def validate_loaded_data(conn):

    print("\nDATABASE RECONCILIATION")

    for table, expected in EXPECTED_COUNTS.items():

        actual = conn.execute(
            text(
                f"SELECT COUNT(*) "
                f"FROM staypulse.{table}"
            )
        ).scalar_one()

        if actual != expected:

            raise ValueError(
                f"{table}: expected {expected:,}, "
                f"found {actual:,}"
            )

        print(
            f"{table}: {actual:,} | PASSED"
        )

    # Revenue reconciliation.

    mismatches = conn.execute(text("""
        SELECT COUNT(*)
        FROM (
            SELECT b.booking_id
            FROM staypulse.bookings b
            LEFT JOIN staypulse.booking_items i
                ON b.booking_id = i.booking_id
            LEFT JOIN staypulse.booking_room_nights n
                ON i.booking_item_id = n.booking_item_id
            GROUP BY
                b.booking_id,
                b.total_booking_value
            HAVING
                COUNT(n.booking_item_id) = 0
                OR ABS(
                    b.total_booking_value
                    - COALESCE(
                        SUM(n.total_night_amount), 0
                    )
                ) > 0.01
        ) AS mismatches
    """)).scalar_one()

    if mismatches:

        raise ValueError(
            f"Revenue reconciliation failed: "
            f"{mismatches}"
        )

    print("Revenue reconciliation: PASSED")

    # Occupied room night reconciliation.

    occupied = conn.execute(text("""
        SELECT COUNT(*)
        FROM staypulse.booking_room_nights
        WHERE is_occupied = TRUE
    """)).scalar_one()

    if occupied != EXPECTED_OCCUPIED_NIGHTS:

        raise ValueError(
            f"Occupied room night mismatch: {occupied}"
        )

    print(
        f"Occupied room nights: "
        f"{occupied:,} | PASSED"
    )

    # Physical property master validation.

    hotels, rooms = conn.execute(text("""
        SELECT
            COUNT(*),
            SUM(contracted_rooms)
        FROM staypulse.physical_properties
        WHERE is_active = TRUE
    """)).one()

    if hotels != 12 or rooms != 815:

        raise ValueError(
            "Physical property master changed."
        )

    listings = conn.execute(text("""
        SELECT COUNT(*)
        FROM staypulse.properties
    """)).scalar_one()

    if listings != 15:

        raise ValueError(
            "Commercial listing count changed."
        )

    print(f"Physical hotels: {hotels} | PASSED")
    print(f"Contracted rooms: {rooms} | PASSED")
    print(f"Commercial listings: {listings} | PASSED")

    print("\nALL DATABASE VALIDATIONS PASSED")


# =====================================================
# 10. MAIN ETL PIPELINE
# =====================================================

def main():

    print("=" * 65)
    print("STAYPULSE V2 - BOOKING ETL PIPELINE")
    print("=" * 65)

    print("\nTarget database:", url.database)
    print("Target host:", url.host)
    print("Environment: DEVELOPMENT")

    # Extract.

    print("\nEXTRACT PHASE")

    guests = extract("guests")
    bookings = extract("bookings")
    items = extract("booking_items")
    nights = extract("booking_room_nights")

    validate_csv_data(
        guests, bookings, items, nights
    )

    dataset = {
        "guests": guests,
        "bookings": bookings,
        "booking_items": items,
        "booking_room_nights": nights
    }

    # Read-only schema checks.

    with engine.connect() as conn:

        validate_schema(conn, dataset)

        current_bookings = conn.execute(text("""
            SELECT COUNT(*)
            FROM staypulse.bookings
        """)).scalar_one()

        database_size = conn.execute(text("""
            SELECT pg_size_pretty(
                pg_database_size(current_database())
            )
        """)).scalar_one()

        print(
            f"\nCurrent bookings: "
            f"{current_bookings:,}"
        )

        print(
            f"Current database size: "
            f"{database_size}"
        )

    # Manual confirmation before destructive operation.

    print("\n" + "=" * 65)
    print("PRE-EXECUTION VALIDATION COMPLETED")
    print("=" * 65)

    print(
        "\nWARNING: This operation will replace "
        "transactional data in the DEVELOPMENT database."
    )

    print(
        "Production database will not be modified."
    )

    confirmation = input(
        "\nType REBUILD-V2 to continue: "
    )

    if confirmation != "REBUILD-V2":

        print("Operation cancelled. No data modified.")
        return

    print("\nTRANSFORM AND LOAD PHASE")

    # Cleanup and loading occur in one transaction.
    # Any exception triggers a complete rollback.

    with engine.begin() as conn:

        cleanup_transactional_data(conn)

        # ---------------------------------------------
        # Load guests
        # ---------------------------------------------

        print("\nSTEP 1: LOAD GUESTS")

        upsert(
            conn,
            guests,
            "guests",
            ["guest_code"]
        )

        guest_master = pd.read_sql("""
            SELECT guest_id, guest_code
            FROM staypulse.guests
        """, conn)

        guest_lookup = dict(zip(
            guest_master["guest_code"],
            guest_master["guest_id"]
        ))

        # ---------------------------------------------
        # Load bookings
        # ---------------------------------------------

        print("\nSTEP 2: LOAD BOOKINGS")

        bookings = resolve_id(
            bookings,
            "guest_code",
            "guest_id",
            guest_lookup
        )

        for column in [
            "checkin_date",
            "checkout_date"
        ]:

            bookings[column] = pd.to_datetime(
                bookings[column]
            ).dt.date

        for column in [
            "booking_created_at",
            "actual_checkin_at",
            "actual_checkout_at",
            "cancelled_at"
        ]:

            bookings[column] = bookings[column].map(
                lambda value:
                datetime.fromisoformat(str(value))
                if pd.notna(value)
                else None
            )

        for column in [
            "total_booking_value",
            "commission_rate"
        ]:

            bookings[column] = bookings[column].map(
                lambda value: Decimal(str(value))
            )

        upsert(
            conn,
            bookings,
            "bookings",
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

        # ---------------------------------------------
        # Load booking items
        # ---------------------------------------------

        print("\nSTEP 3: LOAD BOOKING ITEMS")

        items = resolve_id(
            items,
            "invoice_number",
            "booking_id",
            booking_lookup
        )

        upsert(
            conn,
            items,
            "booking_items",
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

        # ---------------------------------------------
        # Resolve booking item IDs
        # ---------------------------------------------

        print("\nSTEP 4: RESOLVE ROOM NIGHT REFERENCES")

        nights = nights.merge(
            item_master,
            on=[
                "invoice_number",
                "room_sequence"
            ],
            how="left",
            validate="many_to_one"
        )

        if nights["booking_item_id"].isna().any():

            raise ValueError(
                "Unmapped booking items."
            )

        nights["booking_item_id"] = (
            nights["booking_item_id"].astype(int)
        )

        nights = nights.drop(columns=[
            "invoice_number",
            "room_sequence"
        ])

        nights["stay_date"] = pd.to_datetime(
            nights["stay_date"]
        ).dt.date

        for column in [
            "nightly_rate",
            "discount_amount",
            "tax_amount"
        ]:

            nights[column] = nights[column].map(
                lambda value: Decimal(str(value))
            )

        # ---------------------------------------------
        # Load booking room nights
        # ---------------------------------------------

        print("\nSTEP 5: LOAD BOOKING ROOM NIGHTS")

        upsert(
            conn,
            nights,
            "booking_room_nights",
            ["booking_item_id", "stay_date"]
        )

        # ---------------------------------------------
        # Validate before committing
        # ---------------------------------------------

        print("\nSTEP 6: FINAL RECONCILIATION")

        validate_loaded_data(conn)

    print("\nDatabase transaction committed successfully!")

    # Final read-only database summary.

    with engine.connect() as conn:

        database_size = conn.execute(text("""
            SELECT pg_size_pretty(
                pg_database_size(current_database())
            )
        """)).scalar_one()

        print("\nFINAL DATABASE SUMMARY")

        for table in EXPECTED_COUNTS:

            count = conn.execute(
                text(
                    f"SELECT COUNT(*) "
                    f"FROM staypulse.{table}"
                )
            ).scalar_one()

            print(f"{table}: {count:,}")

        print(f"Database size: {database_size}")

    print("\n" + "=" * 65)
    print("STAYPULSE V2 ETL COMPLETED SUCCESSFULLY")
    print("=" * 65)


# =====================================================
# 11. EXECUTION ENTRY POINT
# =====================================================

if __name__ == "__main__":

    try:

        main()

    except Exception as error:

        print("\n" + "=" * 65)
        print("ETL FAILED")
        print("=" * 65)

        print("Error:", error)

        print(
            "If the loading transaction was active, "
            "it has been rolled back. "
            "If it already committed, loaded data remains."
        )

        raise

    finally:

        engine.dispose()
