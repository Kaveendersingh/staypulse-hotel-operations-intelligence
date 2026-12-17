
"""
StayPulse V2 - Daily Inventory Rebuild.

Reconciles physical property inventory with V2 bookings.
Preserves contracted rooms and blocked rooms.
Development database only.
"""

import os
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_generation.config import START_DATE, END_DATE


EXPECTED_HOST = (
    "ep-fancy-frog-bionxizr.c-5."
    "ap-southeast-1.aws.neon.tech"
)

url = make_url(os.environ["DATABASE_URL_V2"])

if url.host != EXPECTED_HOST:
    raise RuntimeError("Unsafe database endpoint.")

if url.database != "staypulse_db":
    raise RuntimeError("Incorrect database.")

engine = create_engine(
    url.set(drivername="postgresql+psycopg")
)


def get_summary(conn):

    return pd.read_sql("""
        SELECT
            COUNT(*) AS inventory_records,
            SUM(crn) AS contracted_room_nights,
            SUM(blocked_rooms) AS blocked_room_nights,
            SUM(srn) AS sellable_room_nights,
            SUM(brn) AS booked_room_nights,
            SUM(urn) AS occupied_room_nights,
            ROUND(
                100.0 * SUM(urn)
                / NULLIF(SUM(srn), 0),
                2
            ) AS occupancy_pct
        FROM staypulse.physical_property_inventory_daily
    """, conn)


def rebuild_inventory(conn):

    query = text("""
        WITH booking_inventory AS (

            SELECT
                p.physical_property_id,
                n.stay_date AS inventory_date,

                COUNT(*) FILTER (
                    WHERE n.is_booked = TRUE
                ) AS booked_rooms,

                COUNT(*) FILTER (
                    WHERE n.is_occupied = TRUE
                ) AS occupied_rooms

            FROM staypulse.booking_room_nights n

            JOIN staypulse.booking_items i
                ON n.booking_item_id = i.booking_item_id

            JOIN staypulse.bookings b
                ON i.booking_id = b.booking_id

            JOIN staypulse.properties p
                ON b.property_id = p.property_id

            WHERE n.stay_date BETWEEN
                :start_date AND :end_date

            GROUP BY
                p.physical_property_id,
                n.stay_date

        ),

        inventory_reconciliation AS (

            SELECT
                d.physical_property_id,
                d.inventory_date,

                COALESCE(
                    b.booked_rooms, 0
                ) AS new_brn,

                COALESCE(
                    b.occupied_rooms, 0
                ) AS new_urn

            FROM
                staypulse.physical_property_inventory_daily d

            LEFT JOIN booking_inventory b
                ON d.physical_property_id =
                   b.physical_property_id
                AND d.inventory_date =
                    b.inventory_date

            WHERE d.inventory_date BETWEEN
                :start_date AND :end_date

        )

        UPDATE
            staypulse.physical_property_inventory_daily d

        SET
            brn = r.new_brn,
            urn = r.new_urn

        FROM inventory_reconciliation r

        WHERE d.physical_property_id =
              r.physical_property_id

        AND d.inventory_date =
            r.inventory_date
    """)

    result = conn.execute(
        query,
        {
            "start_date": START_DATE,
            "end_date": END_DATE
        }
    )

    print(
        f"Inventory records updated: "
        f"{result.rowcount:,}"
    )


def validate_inventory(conn):

    inventory = pd.read_sql("""
        SELECT
            physical_property_id,
            inventory_date,
            crn,
            blocked_rooms,
            srn,
            brn,
            urn
        FROM
            staypulse.physical_property_inventory_daily
        ORDER BY
            physical_property_id,
            inventory_date
    """, conn)

    plan = pd.read_csv(
        PROJECT_ROOT
        / "data"
        / "validation"
        / "daily_inventory_demand_plan.csv"
    )

    inventory["inventory_date"] = pd.to_datetime(
        inventory["inventory_date"]
    )

    plan["inventory_date"] = pd.to_datetime(
        plan["inventory_date"]
    )

    comparison = inventory.merge(
        plan[[
            "physical_property_id",
            "inventory_date",
            "crn",
            "blocked_rooms",
            "srn",
            "target_occupied_rooms"
        ]],
        on=[
            "physical_property_id",
            "inventory_date"
        ],
        how="outer",
        suffixes=("_db", "_plan"),
        validate="one_to_one",
        indicator=True
    )

    checks = {
        "Inventory records": len(inventory) == 4380,

        "Contracted room nights":
            inventory["crn"].sum() == 297475,

        "Blocked room nights":
            inventory["blocked_rooms"].sum() == 8760,

        "Sellable room nights":
            inventory["srn"].sum() == 288715,

        "Occupied room nights":
            inventory["urn"].sum() == 251373,

        "Physical capacity":
            (inventory["urn"] <= inventory["srn"]).all(),

        "Booked capacity":
            (inventory["brn"] <= inventory["srn"]).all(),

        "Occupied versus booked":
            (inventory["urn"] <= inventory["brn"]).all(),

        "Sellable inventory reconciliation":
            (
                inventory["srn"]
                == inventory["crn"]
                - inventory["blocked_rooms"]
            ).all(),

        "Property-date reconciliation":
            comparison["_merge"].eq("both").all(),

        "Contracted capacity preserved":
            comparison["crn_db"].eq(
                comparison["crn_plan"]
            ).all(),

        "Blocked inventory preserved":
            comparison["blocked_rooms_db"].eq(
                comparison["blocked_rooms_plan"]
            ).all(),

        "Sellable inventory preserved":
            comparison["srn_db"].eq(
                comparison["srn_plan"]
            ).all(),

        "Daily demand reconciliation":
            comparison["urn"].eq(
                comparison["target_occupied_rooms"]
            ).all()
    }

    print("\nINVENTORY VALIDATION")

    for name, passed in checks.items():

        status = "PASSED" if passed else "FAILED"

        print(f"{name}: {status}")

    if not all(checks.values()):
        raise RuntimeError(
            "Inventory validation failed. "
            "Transaction will be rolled back."
        )

    print("\nALL INVENTORY VALIDATIONS PASSED")


def print_monthly_summary(conn):

    monthly = pd.read_sql("""
        SELECT
            TO_CHAR(
                inventory_date, 'YYYY-MM'
            ) AS month,

            SUM(srn) AS sellable_nights,

            SUM(brn) AS booked_nights,

            SUM(urn) AS occupied_nights,

            ROUND(
                100.0 * SUM(urn)
                / NULLIF(SUM(srn), 0),
                2
            ) AS occupancy_pct

        FROM
            staypulse.physical_property_inventory_daily

        GROUP BY 1

        ORDER BY 1
    """, conn)

    print("\nMONTHLY OCCUPANCY")

    print(monthly.to_string(index=False))


def main():

    print("=" * 65)
    print("STAYPULSE V2 - INVENTORY REBUILD")
    print("=" * 65)

    print("Environment: DEVELOPMENT")
    print("Database:", url.database)
    print("Host:", url.host)

    with engine.connect() as conn:

        bookings = conn.execute(text("""
            SELECT COUNT(*)
            FROM staypulse.bookings
        """)).scalar_one()

        if bookings != 71196:
            raise RuntimeError(
                "Unexpected booking count."
            )

        print("\nINVENTORY BEFORE REBUILD")

        print(
            get_summary(conn).to_string(index=False)
        )

    confirmation = input(
        "\nType REBUILD-INVENTORY-V2 to continue: "
    )

    if confirmation != "REBUILD-INVENTORY-V2":
        print("Operation cancelled.")
        return

    with engine.begin() as conn:

        rebuild_inventory(conn)

        validate_inventory(conn)

        print("\nINVENTORY AFTER REBUILD")

        print(
            get_summary(conn).to_string(index=False)
        )

        print_monthly_summary(conn)

    print("\nTransaction committed successfully.")

    print("=" * 65)
    print("INVENTORY REBUILD COMPLETED")
    print("=" * 65)


if __name__ == "__main__":

    try:
        main()
    finally:
        engine.dispose()

