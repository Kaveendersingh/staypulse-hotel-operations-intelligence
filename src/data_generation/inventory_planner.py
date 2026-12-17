
"""
StayPulse V2 - Inventory and Demand Planning Engine.

Read-only development database inventory extraction.
"""

import os
from math import ceil
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from config import (
    DEMAND_CONFIG,
    MONTHLY_DEMAND_WEIGHTS,
    START_DATE,
    END_DATE,
    PROJECT_ROOT,
)

EXPECTED_HOST = (
    "ep-fancy-frog-bionxizr.c-5."
    "ap-southeast-1.aws.neon.tech"
)

OUTPUT_DIR = PROJECT_ROOT / "data" / "validation"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def get_engine():

    url = make_url(os.environ["DATABASE_URL_V2"])

    if url.host != EXPECTED_HOST:
        raise RuntimeError(
            "Unsafe database endpoint. Operation stopped."
        )

    return create_engine(
        url.set(drivername="postgresql+psycopg")
    )


def load_inventory():

    engine = get_engine()

    query = """
        SELECT
            i.physical_property_id,
            p.property_name,
            i.inventory_date,
            i.crn,
            i.blocked_rooms,
            i.srn
        FROM staypulse.physical_property_inventory_daily i
        JOIN staypulse.physical_properties p
            USING (physical_property_id)
        WHERE p.is_active = TRUE
        AND i.inventory_date BETWEEN %(start)s AND %(end)s
        ORDER BY
            i.physical_property_id,
            i.inventory_date
    """

    try:
        with engine.connect() as conn:
            inventory = pd.read_sql(
                query,
                conn,
                params={
                    "start": START_DATE,
                    "end": END_DATE,
                },
            )
    finally:
        engine.dispose()

    inventory["inventory_date"] = pd.to_datetime(
        inventory["inventory_date"]
    )

    return inventory


def calculate_demand(inventory):

    df = inventory.copy()

    target = DEMAND_CONFIG["target_occupancy"]
    minimum = DEMAND_CONFIG["minimum_daily_occupancy"]
    maximum = DEMAND_CONFIG["maximum_daily_occupancy"]

    df["month"] = df["inventory_date"].dt.month

    df["demand_weight"] = df["month"].map(
        MONTHLY_DEMAND_WEIGHTS
    )

    # Normalize seasonal demand to achieve
    # the weighted annual occupancy target.

    low, high = 0.0, 3.0

    for _ in range(60):

        factor = (low + high) / 2

        rates = (
            df["demand_weight"] * factor
        ).clip(minimum, maximum)

        achieved = (
            (rates * df["srn"]).sum()
            / df["srn"].sum()
        )

        if achieved < target:
            low = factor
        else:
            high = factor

    df["target_occupancy"] = (
        df["demand_weight"] * ((low + high) / 2)
    ).clip(minimum, maximum)

    df["target_occupied_rooms"] = (
        df["srn"] * df["target_occupancy"]
    ).round().astype(int)

    df["target_occupied_rooms"] = (
        df["target_occupied_rooms"].clip(
            lower=0,
            upper=df["srn"]
        )
    )

    return df


def generate_summary(plan):

    available = int(plan["srn"].sum())

    occupied = int(
        plan["target_occupied_rooms"].sum()
    )

    success_rate = (
        1
        - DEMAND_CONFIG["cancellation_rate"]
        - DEMAND_CONFIG["no_show_rate"]
    )

    estimated_bookings = ceil(
        occupied / (
            DEMAND_CONFIG["average_length_of_stay"]
            * DEMAND_CONFIG["average_rooms_per_booking"]
            * success_rate
        )
    )

    print("=" * 60)
    print("STAYPULSE V2 - INVENTORY DEMAND PLAN")
    print("=" * 60)

    print(f"Physical hotels: "
          f"{plan['physical_property_id'].nunique()}")

    print(f"Inventory records: {len(plan):,}")
    print(f"Available room nights: {available:,}")
    print(f"Target occupied nights: {occupied:,}")
    print(f"Target occupancy: {occupied / available:.2%}")
    print(f"Estimated bookings: {estimated_bookings:,}")

    monthly = plan.groupby("month").agg(
        available_nights=("srn", "sum"),
        target_nights=("target_occupied_rooms", "sum")
    )

    monthly["occupancy_pct"] = (
        monthly["target_nights"]
        / monthly["available_nights"]
        * 100
    ).round(2)

    print("\nMONTHLY DEMAND PLAN")
    print(monthly.to_string())

    monthly.to_csv(
        OUTPUT_DIR / "monthly_demand_plan.csv"
    )

    plan.to_csv(
        OUTPUT_DIR / "daily_inventory_demand_plan.csv",
        index=False
    )

    print("\nValidation files generated successfully.")


def main():

    inventory = load_inventory()

    if inventory.empty:
        raise RuntimeError("Inventory is empty.")

    if inventory["srn"].sum() <= 0:
        raise RuntimeError("No sellable inventory.")

    plan = calculate_demand(inventory)

    assert (
        plan["target_occupied_rooms"] <= plan["srn"]
    ).all(), "Inventory capacity violation."

    generate_summary(plan)


if __name__ == "__main__":
    main()
