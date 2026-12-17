
"""
StayPulse V2 - Synthetic Booking Generation.

Converts validated room allocations into ETL-compatible
guest, booking, booking-item and room-night datasets.

Database access is read-only.
"""

import random
from collections import defaultdict, Counter
from datetime import datetime, timedelta, time
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

import pandas as pd
from faker import Faker

from config import (
    RANDOM_SEED,
    PROJECT_ROOT,
    DEMAND_CONFIG,
    MONTHLY_DEMAND_WEIGHTS,
    START_DATE,
    END_DATE,
)

from inventory_planner import get_engine


OUTPUT_DIR = PROJECT_ROOT / "data" / "raw_v2"
VALIDATION_DIR = PROJECT_ROOT / "data" / "validation"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

rng = random.Random(RANDOM_SEED)

fake = Faker()
fake.seed_instance(RANDOM_SEED)


def money(value):
    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


def load_master_data():

    engine = get_engine()

    try:
        with engine.connect() as conn:

            listings = pd.read_sql("""
                SELECT
                    p.property_id,
                    p.physical_property_id,
                    p.listing_type,
                    c.currency_code,
                    ct.timezone
                FROM staypulse.properties p
                JOIN staypulse.physical_properties pp
                    USING (physical_property_id)
                JOIN staypulse.cities ct USING (city_id)
                JOIN staypulse.countries c USING (country_id)
                WHERE p.is_active AND pp.is_active
                ORDER BY p.property_id
            """, conn).to_dict("records")

            rooms = pd.read_sql("""
                SELECT
                    property_room_type_id,
                    physical_property_id,
                    base_nightly_rate,
                    max_occupancy,
                    total_rooms
                FROM staypulse.property_room_types
                WHERE is_active
                ORDER BY property_room_type_id
            """, conn, coerce_float=False).set_index(
                "property_room_type_id"
            ).to_dict("index")

            sources = pd.read_sql("""
                SELECT *
                FROM staypulse.booking_sources
                WHERE is_active
            """, conn).set_index(
                "source_code"
            ).to_dict("index")

            statuses = pd.read_sql("""
                SELECT *
                FROM staypulse.booking_statuses
            """, conn).set_index(
                "status_code"
            ).to_dict("index")

    finally:
        engine.dispose()

    return listings, rooms, sources, statuses


def select_listing(pid, listing_groups):

    available = listing_groups[pid]

    main = [
        p for p in available
        if p["listing_type"] == "Main"
    ]

    dual = [
        p for p in available
        if p["listing_type"] == "Dual"
    ]

    if dual and rng.random() < DEMAND_CONFIG[
        "dual_listing_booking_share"
    ]:
        return rng.choice(dual)

    return rng.choice(main or available)


def build_booking_plan(allocations, rooms):

    plan = []

    for row in allocations.itertuples(index=False):

        arrival = row.checkin_date.date()
        departure = row.checkout_date.date()

        plan.append({
            "physical_property_id": row.physical_property_id,
            "property_room_type_id": row.property_room_type_id,
            "checkin_date": arrival,
            "checkout_date": departure,
            "room_count": int(row.room_count),
            "status": (
                "CHECKED_OUT"
                if departure <= END_DATE
                else "CHECKED_IN"
            )
        })

    successful = len(plan)

    cancellation_rate = DEMAND_CONFIG[
        "cancellation_rate"
    ]

    no_show_rate = DEMAND_CONFIG[
        "no_show_rate"
    ]

    historical_total = round(
        successful / (
            1 - cancellation_rate - no_show_rate
        )
    )

    cancelled = round(
        historical_total * cancellation_rate
    )

    no_show = historical_total - successful - cancelled

    successful_plan = list(plan)

    # Cancelled and no-show bookings do not consume
    # occupied inventory.

    for status, count in [
        ("CANCELLED", cancelled),
        ("NO_SHOW", no_show)
    ]:

        for _ in range(count):

            booking = dict(rng.choice(successful_plan))
            booking["status"] = status
            plan.append(booking)

    # Generate future confirmed reservations.
    # Enforce category capacity for all future stay dates.

    future_days = DEMAND_CONFIG["future_booking_days"]

    future_target = round(historical_total * 0.04)

    future_capacity = defaultdict(int)

    room_ids = list(rooms)

    generated = 0
    attempts = 0

    while generated < future_target:

        attempts += 1

        if attempts > future_target * 100:
            break

        category_id = rng.choice(room_ids)
        room = rooms[category_id]

        pid = room["physical_property_id"]

        arrival = END_DATE + timedelta(
            days=rng.randint(1, future_days)
        )

        duration = rng.choices(
            [1, 2, 3, 4, 5, 7],
            weights=[15, 20, 30, 15, 10, 10]
        )[0]

        departure = arrival + timedelta(days=duration)

        room_count = rng.choices(
            [1, 2, 3],
            weights=[82, 16, 2]
        )[0]

        stay_dates = [
            arrival + timedelta(days=i)
            for i in range(duration)
        ]

        # Conservative future sellable capacity assumption.
        capacity = int(room["total_rooms"] * 0.90)

        if any(
            future_capacity[(category_id, day)]
            + room_count > capacity
            for day in stay_dates
        ):
            continue

        for day in stay_dates:
            future_capacity[
                (category_id, day)
            ] += room_count

        plan.append({
            "physical_property_id": pid,
            "property_room_type_id": category_id,
            "checkin_date": arrival,
            "checkout_date": departure,
            "room_count": room_count,
            "status": "CONFIRMED"
        })

        generated += 1

    print("Future booking target:", future_target)
    print("Future bookings generated:", generated)

    plan.sort(
        key=lambda x: x["checkin_date"]
    )

    return plan


def generate_dataset(
    plan, listings, rooms, sources, statuses
):

    listing_groups = defaultdict(list)

    for listing in listings:
        listing_groups[
            listing["physical_property_id"]
        ].append(listing)

    source_codes = [
        "BDC", "AGODA", "EXPEDIA", "TRIP",
        "WEBSITE", "APP", "CALL", "WALKIN",
        "OBA", "TA", "CORPORATE", "PROMOTER"
    ]

    source_weights = [
        25, 15, 5, 3, 10, 7,
        8, 10, 5, 5, 5, 2
    ]

    guests = []
    bookings = []
    items = []
    nights = []

    for index, booking in enumerate(plan, start=1):

        pid = booking["physical_property_id"]

        listing = select_listing(
            pid, listing_groups
        )

        room_id = booking["property_room_type_id"]
        room = rooms[room_id]

        assert room["physical_property_id"] == pid

        arrival = booking["checkin_date"]
        departure = booking["checkout_date"]

        duration = (departure - arrival).days
        status = booking["status"]

        invoice = f"SPV2B{index:09d}"

        # Guest generation and repeat customers.

        if guests and rng.random() < DEMAND_CONFIG[
            "repeat_guest_rate"
        ]:

            guest = rng.choice(guests)

        else:

            guest = {
                "guest_code": f"SPV2G{len(guests)+1:08d}",
                "first_name": fake.first_name(),
                "last_name": fake.last_name(),
                "guest_segment": rng.choice([
                    "Leisure", "Business", "Family",
                    "Corporate", "Long Stay", "Group"
                ])
            }

            guests.append(guest)

        source = rng.choices(
            source_codes,
            weights=source_weights
        )[0]

        if status == "CONFIRMED" and source == "WALKIN":
            source = "CALL"

        source_data = sources[source]

        timezone = ZoneInfo(listing["timezone"])

        cin = datetime.combine(
            arrival, time(14), timezone
        )

        cout = datetime.combine(
            departure, time(12), timezone
        )

        cutoff = datetime.combine(
            END_DATE, time(23, 59, 59), timezone
        )

        lead_days = (
            0 if source == "WALKIN"
            else rng.randint(1, 30)
        )

        created = min(
            cin - timedelta(days=lead_days, hours=1),
            cutoff
        )

        total = Decimal("0.00")
        adults_total = 0
        children_total = 0

        for sequence in range(
            1, booking["room_count"] + 1
        ):

            max_occupancy = int(room["max_occupancy"])

            adults = rng.randint(
                1, min(2, max_occupancy)
            )

            children = rng.randint(
                0, min(2, max_occupancy - adults)
            )

            adults_total += adults
            children_total += children

            items.append({
                "invoice_number": invoice,
                "room_sequence": sequence,
                "property_room_type_id": room_id,
                "adults": adults,
                "children": children,
                "item_status": statuses[status][
                    "status_name"
                ]
            })

            for offset in range(duration):

                day = arrival + timedelta(days=offset)

                seasonal_factor = Decimal(str(
                    MONTHLY_DEMAND_WEIGHTS[day.month]
                ))

                price_factor = Decimal(str(
                    rng.choice([0.9, 1.0, 1.1, 1.2])
                ))

                base_rate = Decimal(str(
                    room["base_nightly_rate"]
                ))

                rate = money(
                    base_rate
                    * seasonal_factor
                    * price_factor
                )

                discount = money(
                    rate * Decimal(str(
                        rng.choice([0, 0, 0.05, 0.10])
                    ))
                )

                tax = money(0)

                total += rate - discount + tax

                nights.append({
                    "invoice_number": invoice,
                    "room_sequence": sequence,
                    "stay_date": day,
                    "nightly_rate": rate,
                    "discount_amount": discount,
                    "tax_amount": tax,
                    "is_booked": status not in [
                        "CANCELLED", "NO_SHOW"
                    ],
                    "is_occupied": (
                        status in [
                            "CHECKED_IN", "CHECKED_OUT"
                        ]
                        and day <= END_DATE
                    )
                })

        commission = 0

        if source_data["is_commissionable"]:

            if listing["currency_code"] == "AED":
                commission = rng.choice([5, 10, 15, 20])
            else:
                commission = rng.choice([5, 10, 15])

        cancelled_at = None

        if status == "CANCELLED":

            cancelled_at = min(
                created + (cin - created) / 2,
                cutoff
            ).isoformat()

        bookings.append({
            "invoice_number": invoice,
            "property_id": listing["property_id"],
            "guest_code": guest["guest_code"],
            "booking_source_id": source_data[
                "booking_source_id"
            ],
            "booking_status_id": statuses[status][
                "booking_status_id"
            ],
            "booking_created_at": created.isoformat(),
            "checkin_date": arrival,
            "checkout_date": departure,
            "actual_checkin_at": (
                cin.isoformat()
                if status in [
                    "CHECKED_IN", "CHECKED_OUT"
                ] else None
            ),
            "actual_checkout_at": (
                cout.isoformat()
                if status == "CHECKED_OUT"
                else None
            ),
            "adults": adults_total,
            "children": children_total,
            "currency_code": listing["currency_code"],
            "total_booking_value": total,
            "commission_rate": commission,
            "cancellation_reason": (
                rng.choice([
                    "Change of travel plans",
                    "Guest requested cancellation",
                    "Duplicate reservation",
                    "Personal reasons"
                ])
                if status == "CANCELLED"
                else None
            ),
            "cancelled_at": cancelled_at
        })

    return {
        "guests": pd.DataFrame(guests),
        "bookings": pd.DataFrame(bookings),
        "booking_items": pd.DataFrame(items),
        "booking_room_nights": pd.DataFrame(nights)
    }


def validate_dataset(dataset, statuses, listings, rooms):

    guests = dataset["guests"]
    bookings = dataset["bookings"]
    items = dataset["booking_items"]
    nights = dataset["booking_room_nights"]

    assert guests["guest_code"].is_unique
    assert bookings["invoice_number"].is_unique

    assert not items.duplicated([
        "invoice_number", "room_sequence"
    ]).any()

    assert not nights.duplicated([
        "invoice_number",
        "room_sequence",
        "stay_date"
    ]).any()

    assert bookings["guest_code"].isin(
        guests["guest_code"]
    ).all()

    assert items["invoice_number"].isin(
        bookings["invoice_number"]
    ).all()

    assert (
        bookings["checkout_date"]
        > bookings["checkin_date"]
    ).all()

    assert not (
        nights["is_occupied"]
        & ~nights["is_booked"]
    ).any()

    # Revenue reconciliation.

    calculated = (
        nights["nightly_rate"]
        - nights["discount_amount"]
        + nights["tax_amount"]
    )

    totals = calculated.groupby(
        nights["invoice_number"]
    ).sum()

    expected = bookings.set_index(
        "invoice_number"
    )["total_booking_value"]

    assert totals.reindex(expected.index).eq(
        expected
    ).all(), "Revenue mismatch."

    # Independent physical inventory reconciliation.

    property_map = {
        p["property_id"]: p["physical_property_id"]
        for p in listings
    }

    booking_property = bookings.set_index(
        "invoice_number"
    )["property_id"].map(property_map)

    occupied = nights.loc[
        nights["is_occupied"]
    ].copy()

    occupied["physical_property_id"] = occupied[
        "invoice_number"
    ].map(booking_property)

    occupied["inventory_date"] = pd.to_datetime(
        occupied["stay_date"]
    )

    daily = occupied.groupby([
        "physical_property_id", "inventory_date"
    ]).size().rename("actual_occupied")

    demand = pd.read_csv(
        VALIDATION_DIR
        / "daily_inventory_demand_plan.csv",
        parse_dates=["inventory_date"]
    ).set_index([
        "physical_property_id", "inventory_date"
    ])

    demand = demand.join(daily)

    demand["actual_occupied"] = demand[
        "actual_occupied"
    ].fillna(0)

    assert demand["actual_occupied"].eq(
        demand["target_occupied_rooms"]
    ).all(), "Daily occupancy mismatch."

    assert (
        demand["actual_occupied"] <= demand["srn"]
    ).all(), "Physical capacity violation."

    # Confirm that room categories belong to the
    # same physical hotel as their commercial listing.

    category_property = {
        key: value["physical_property_id"]
        for key, value in rooms.items()
    }

    assert items["property_room_type_id"].map(
        category_property
    ).eq(
        items["invoice_number"].map(booking_property)
    ).all(), "Room category property mismatch."

    category_nights = occupied.merge(
        items[[
            "invoice_number",
            "room_sequence",
            "property_room_type_id"
        ]],
        on=["invoice_number", "room_sequence"],
        validate="many_to_one"
    )

    category_usage = category_nights.groupby([
        "property_room_type_id", "inventory_date"
    ]).size().reset_index(name="occupied_rooms")

    category_usage["capacity"] = category_usage[
        "property_room_type_id"
    ].map({
        key: value["total_rooms"]
        for key, value in rooms.items()
    })

    assert (
        category_usage["occupied_rooms"]
        <= category_usage["capacity"]
    ).all(), "Room category capacity violation."

    status_map = {
        value["booking_status_id"]: key
        for key, value in statuses.items()
    }

    print("\nBOOKING STATUS DISTRIBUTION")

    print(
        bookings["booking_status_id"]
        .map(status_map)
        .value_counts()
        .to_string()
    )

    print("\nVALIDATION SUMMARY")
    print("Unique guests:", len(guests))
    print("Total bookings:", len(bookings))
    print("Total booking items:", len(items))
    print("Total room nights:", len(nights))
    print("Occupied room nights:", len(occupied))

    print(
        "Occupancy:",
        f"{len(occupied) / demand['srn'].sum():.2%}"
    )

    print("Revenue reconciliation: PASSED")
    print("Daily demand reconciliation: PASSED")
    print("Physical capacity validation: PASSED")
    print("Room category validation: PASSED")
    print("Duplicate validation: PASSED")


def main():

    print("=" * 60)
    print("STAYPULSE V2 - BOOKING GENERATOR")
    print("=" * 60)

    allocations = pd.read_csv(
        VALIDATION_DIR / "booking_allocations.csv",
        parse_dates=[
            "checkin_date", "checkout_date"
        ]
    )

    listings, rooms, sources, statuses = (
        load_master_data()
    )

    plan = build_booking_plan(
        allocations, rooms
    )

    dataset = generate_dataset(
        plan, listings, rooms, sources, statuses
    )

    validate_dataset(
        dataset, statuses, listings, rooms
    )

    print("\nCSV EXPORT")

    for name, dataframe in dataset.items():

        output = OUTPUT_DIR / f"{name}.csv"

        dataframe.to_csv(
            output, index=False
        )

        print(
            f"{output.name}: "
            f"{len(dataframe):,} records"
        )

    print("\nDATA GENERATION SUCCESSFUL")


if __name__ == "__main__":
    main()
