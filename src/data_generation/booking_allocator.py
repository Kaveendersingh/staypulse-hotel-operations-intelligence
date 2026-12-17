
"""
StayPulse V2 - Inventory-aware booking allocation engine.

Allocates occupied stays against daily demand targets
and room-category capacity.

No database writes.
"""

import random
from collections import defaultdict
from datetime import timedelta

import pandas as pd

from config import RANDOM_SEED, PROJECT_ROOT
from inventory_planner import get_engine


OUTPUT_DIR = PROJECT_ROOT / "data" / "validation"

rng = random.Random(RANDOM_SEED)


def load_data():

    plan = pd.read_csv(
        OUTPUT_DIR / "daily_inventory_demand_plan.csv",
        parse_dates=["inventory_date"]
    )

    engine = get_engine()

    try:
        with engine.connect() as conn:

            rooms = pd.read_sql("""
                SELECT
                    property_room_type_id,
                    physical_property_id,
                    total_rooms,
                    max_occupancy,
                    base_nightly_rate
                FROM staypulse.property_room_types
                WHERE is_active = TRUE
                ORDER BY
                    physical_property_id,
                    property_room_type_id
            """, conn)

    finally:
        engine.dispose()

    return plan, rooms


def allocate_bookings(plan, rooms):

    allocations = []

    remaining = {}
    category_remaining = {}

    room_groups = {
        pid: group.to_dict("records")
        for pid, group in rooms.groupby(
            "physical_property_id"
        )
    }

    # Initialize physical and category capacity.

    for row in plan.itertuples(index=False):

        pid = row.physical_property_id
        day = row.inventory_date.date()

        remaining[(pid, day)] = int(
            row.target_occupied_rooms
        )

        categories = room_groups[pid]

        if sum(r["total_rooms"] for r in categories) != row.crn:
            raise RuntimeError(
                f"Room category inventory mismatch: {pid}"
            )

        capacity = {
            r["property_room_type_id"]: int(r["total_rooms"])
            for r in categories
        }

        # Allocate blocked rooms across categories.

        for _ in range(int(row.blocked_rooms)):

            available = [
                key for key, value in capacity.items()
                if value > 0
            ]

            selected = rng.choices(
                available,
                weights=[capacity[key] for key in available]
            )[0]

            capacity[selected] -= 1

        for category, count in capacity.items():

            category_remaining[
                (pid, category, day)
            ] = count

    booking_number = 0

    # Allocate stays in chronological order.

    for pid, property_plan in plan.groupby(
        "physical_property_id"
    ):

        categories = room_groups[pid]

        dates = sorted(
            property_plan["inventory_date"].dt.date
        )

        last_day = dates[-1]

        for arrival in dates:

            while remaining[(pid, arrival)] > 0:

                desired_duration = rng.choices(
                    [1, 2, 3, 4, 5, 7, 10, 15],
                    weights=[15, 20, 25, 15, 10, 10, 4, 1]
                )[0]

                desired_rooms = rng.choices(
                    [1, 2, 3],
                    weights=[82, 16, 2]
                )[0]

                duration = min(
                    desired_duration,
                    (last_day - arrival).days + 1
                )

                selected_category = None
                room_count = 0

                while duration > 0:

                    stay_dates = [
                        arrival + timedelta(days=i)
                        for i in range(duration)
                    ]

                    physical_capacity = min(
                        remaining[(pid, day)]
                        for day in stay_dates
                    )

                    candidates = []

                    for category in categories:

                        category_id = category[
                            "property_room_type_id"
                        ]

                        available = min(
                            category_remaining[
                                (pid, category_id, day)
                            ]
                            for day in stay_dates
                        )

                        feasible = min(
                            available,
                            physical_capacity,
                            desired_rooms
                        )

                        if feasible > 0:

                            candidates.append(
                                (category_id, feasible)
                            )

                    if candidates:

                        selected_category, room_count = (
                            rng.choices(
                                candidates,
                                weights=[
                                    candidate[1]
                                    for candidate in candidates
                                ]
                            )[0]
                        )

                        break

                    duration -= 1

                if selected_category is None:

                    raise RuntimeError(
                        f"Allocation failed: {pid}, {arrival}"
                    )

                booking_number += 1

                departure = arrival + timedelta(
                    days=duration
                )

                allocations.append({
                    "allocation_id": booking_number,
                    "physical_property_id": pid,
                    "property_room_type_id": selected_category,
                    "checkin_date": arrival,
                    "checkout_date": departure,
                    "length_of_stay": duration,
                    "room_count": room_count,
                    "occupied_room_nights": (
                        duration * room_count
                    )
                })

                for day in stay_dates:

                    remaining[(pid, day)] -= room_count

                    category_remaining[
                        (pid, selected_category, day)
                    ] -= room_count

    assert all(
        value == 0
        for value in remaining.values()
    ), "Unallocated daily demand."

    assert all(
        value >= 0
        for value in category_remaining.values()
    ), "Room category capacity violation."

    return pd.DataFrame(allocations)


def validate_allocations(allocations, plan):

    expected = int(
        plan["target_occupied_rooms"].sum()
    )

    actual = int(
        allocations["occupied_room_nights"].sum()
    )

    available = int(plan["srn"].sum())

    assert expected == actual, (
        "Occupied room night reconciliation failed."
    )

    assert allocations["allocation_id"].is_unique

    assert (
        allocations["length_of_stay"] > 0
    ).all()

    assert (
        allocations["room_count"] > 0
    ).all()

    # Independently reconcile every property-day.

    daily_actual = defaultdict(int)

    for row in allocations.itertuples(index=False):

        for offset in range(row.length_of_stay):

            day = row.checkin_date + timedelta(
                days=offset
            )

            daily_actual[
                (row.physical_property_id, day)
            ] += row.room_count

    mismatches = 0
    violations = 0

    for row in plan.itertuples(index=False):

        actual_rooms = daily_actual[
            (
                row.physical_property_id,
                row.inventory_date.date()
            )
        ]

        if actual_rooms != row.target_occupied_rooms:
            mismatches += 1

        if actual_rooms > row.srn:
            violations += 1

    assert mismatches == 0
    assert violations == 0

    print("=" * 60)
    print("STAYPULSE V2 - BOOKING ALLOCATION")
    print("=" * 60)

    print(f"Successful stay allocations: {len(allocations):,}")
    print(f"Target occupied nights: {expected:,}")
    print(f"Allocated occupied nights: {actual:,}")
    print(f"Occupancy: {actual / available:.2%}")

    print(
        f"Average length of stay: "
        f"{allocations['length_of_stay'].mean():.2f}"
    )

    print(
        f"Average rooms per booking: "
        f"{allocations['room_count'].mean():.2f}"
    )

    print(f"Daily demand mismatches: {mismatches}")
    print(f"Capacity violations: {violations}")
    print("Room category capacity: PASSED")
    print("Validation: PASSED")


def main():

    plan, rooms = load_data()

    allocations = allocate_bookings(plan, rooms)

    validate_allocations(allocations, plan)

    output = OUTPUT_DIR / "booking_allocations.csv"

    allocations.to_csv(output, index=False)

    print(f"\nOutput saved: {output.name}")


if __name__ == "__main__":
    main()
