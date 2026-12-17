
"""StayPulse V2 - Smart Locks and Maintenance Rebuild."""

import os
import sys
import random
from collections import defaultdict
from pathlib import Path
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_generation.config import (
    START_DATE,
    END_DATE,
    RANDOM_SEED
)

# --------------------------------------------------
# Database safety
# --------------------------------------------------

EXPECTED_HOST = (
    "ep-fancy-frog-bionxizr.c-5."
    "ap-southeast-1.aws.neon.tech"
)

url = make_url(os.environ["DATABASE_URL_V2"])

if (
    url.host != EXPECTED_HOST
    or url.database != "staypulse_db"
):
    raise RuntimeError(
        "Unsafe database endpoint. Operation stopped."
    )

engine = create_engine(
    url.set(drivername="postgresql+psycopg"),
    pool_pre_ping=True
)

rng = random.Random(RANDOM_SEED)

UTC = timezone.utc

START = datetime.combine(
    START_DATE,
    datetime.min.time(),
    tzinfo=UTC
)

CUTOFF = datetime.combine(
    END_DATE,
    datetime.max.time(),
    tzinfo=UTC
)

events = []
tickets = []
asset_updates = []

latest_event = {}
latest_maintenance = {}

fx_rates = {}


# --------------------------------------------------
# Helper functions
# --------------------------------------------------

def add_event(
    lock_id,
    event_type,
    status,
    event_at,
    battery=None,
    failure=None,
    description=None
):
    if not START <= event_at <= CUTOFF:
        raise ValueError("Event outside reporting period")

    events.append({
        "lock_id": lock_id,
        "event_type": event_type,
        "event_status": status,
        "event_at": event_at,
        "battery_level": battery,
        "failure_reason": failure,
        "event_description": description,
        "created_at": event_at
    })

    latest_event[lock_id] = max(
        latest_event.get(lock_id, START),
        event_at
    )


def local_cost(currency, report_date, usd_cost):
    rate = fx_rates.get((currency, report_date))

    if rate is None or rate <= 0:
        raise ValueError(
            f"Missing FX rate: {currency}, {report_date}"
        )

    return (
        Decimal(str(usd_cost)) / rate
    ).quantize(Decimal("0.01"))


def add_ticket(
    lock_id,
    currency,
    maintenance_type,
    category,
    priority,
    reported_at,
    sla_minutes,
    department,
    pending=False,
    battery_before=None,
    battery_after=None,
    usd_cost=0
):
    completed_at = None
    assigned_at = reported_at + timedelta(
        minutes=rng.randint(5, 20)
    )

    if pending:

        if rng.random() < 0.5:
            status = "Open"
            assigned_at = None
        else:
            status = "In Progress"

        cost = Decimal("0.00")
        notes = "Awaiting maintenance completion"

    else:

        # Synthetic SLA performance
        if rng.random() < 0.83:
            duration = rng.randint(
                max(25, int(sla_minutes * 0.35)),
                sla_minutes
            )
        else:
            duration = rng.randint(
                sla_minutes + 1,
                sla_minutes * 3
            )

        completed_at = reported_at + timedelta(
            minutes=duration
        )

        if completed_at > CUTOFF:
            raise ValueError(
                "Maintenance completion after cutoff"
            )

        status = "Completed"

        cost = local_cost(
            currency,
            reported_at.date(),
            usd_cost
        )

        notes = "Synthetic maintenance completed"

        latest_maintenance[lock_id] = max(
            latest_maintenance.get(lock_id, START),
            completed_at
        )

    tickets.append({
        "lock_id": lock_id,
        "maintenance_type": maintenance_type,
        "maintenance_category": category,
        "priority": priority,
        "reported_at": reported_at,
        "assigned_at": assigned_at,
        "completed_at": completed_at,
        "sla_minutes": sla_minutes,
        "responsible_department": department,
        "maintenance_status": status,
        "battery_before": battery_before,
        "battery_after": (
            battery_after if not pending else None
        ),
        "maintenance_cost": cost,
        "currency_code": currency,
        "resolution_notes": notes,
        "created_at": reported_at,
        "updated_at": (
            completed_at
            or assigned_at
            or reported_at
        )
    })

    return completed_at


def bulk_insert(conn, table, records):

    if not records:
        return

    columns = list(records[0].keys())

    query = text(f"""
        INSERT INTO staypulse.{table}
        ({", ".join(columns)})
        VALUES
        ({", ".join(":" + c for c in columns)})
    """)

    for start in range(0, len(records), 1000):
        batch = records[start:start + 1000]

        conn.execute(query, batch)

        print(
            f"{table}: "
            f"{min(start + 1000, len(records)):,}"
            f"/{len(records):,}"
        )


# --------------------------------------------------
# Read and validate existing data
# --------------------------------------------------

def preflight(conn):

    expected = {
        "smart_locks": 676,
        "bookings": 71196,
        "checkin_events": 58874,
        "guest_communications": 236274
    }

    for table, target in expected.items():

        actual = conn.execute(text(
            f"SELECT COUNT(*) FROM staypulse.{table}"
        )).scalar_one()

        if actual != target:
            raise RuntimeError(
                f"{table}: expected {target}, found {actual}"
            )

        print(f"{table}: {actual:,} | PASSED")


def read_data(conn):

    locks = conn.execute(text("""
        SELECT
            l.lock_id,
            l.physical_property_id,
            l.bridge_code,
            l.operational_status,
            l.go_live_date,
            c.currency_code
        FROM staypulse.smart_locks l
        JOIN staypulse.physical_properties p
            ON p.physical_property_id =
               l.physical_property_id
        JOIN staypulse.cities ci
            ON ci.city_id = p.city_id
        JOIN staypulse.countries c
            ON c.country_id = ci.country_id
        ORDER BY l.lock_id
    """)).mappings().all()

    if len(locks) != 676:
        raise ValueError("Unexpected lock master count")

    for lock in locks:

        if (
            lock["operational_status"] != "Live"
            or not lock["bridge_code"]
            or lock["go_live_date"] is None
            or lock["go_live_date"] > START_DATE
        ):
            raise ValueError(
                f"Invalid lock master: {lock['lock_id']}"
            )

    rates = conn.execute(text("""
        SELECT
            currency_code,
            rate_date,
            usd_conversion_rate
        FROM staypulse.exchange_rates
        WHERE rate_date BETWEEN :start AND :end
    """), {
        "start": START_DATE,
        "end": END_DATE
    }).mappings().all()

    for row in rates:

        key = (
            row["currency_code"].strip(),
            row["rate_date"]
        )

        if key in fx_rates:
            raise ValueError(f"Duplicate FX rate: {key}")

        fx_rates[key] = Decimal(
            str(row["usd_conversion_rate"])
        )

    return locks


# --------------------------------------------------
# Battery history
# --------------------------------------------------

def generate_battery_history(locks):

    print("\nGENERATING BATTERY HISTORY")

    days = list(range(
        0,
        (END_DATE - START_DATE).days + 1,
        7
    ))

    last_day = (END_DATE - START_DATE).days

    if days[-1] != last_day:
        days.append(last_day)

    for lock in locks:

        lock_id = lock["lock_id"]
        currency = lock["currency_code"].strip()

        battery = rng.randint(55, 98)

        for index, day in enumerate(days):

            timestamp = START + timedelta(
                days=day,
                hours=9
            )

            if index > 0:
                battery = max(
                    1,
                    battery - rng.randint(1, 5)
                )

            add_event(
                lock_id,
                "Battery Reading",
                "Warning" if battery <= 20
                else "Informational",
                timestamp,
                battery=battery,
                description="Weekly battery telemetry"
            )

            if battery <= 20:

                critical = battery <= 10
                priority = "Critical" if critical else "High"
                sla = 60 if critical else 240

                pending = day == last_day

                new_battery = rng.randint(95, 100)

                completed_at = add_ticket(
                    lock_id=lock_id,
                    currency=currency,
                    maintenance_type="Battery Replacement",
                    category="Preventive",
                    priority=priority,
                    reported_at=timestamp,
                    sla_minutes=sla,
                    department="Housekeeping",
                    pending=pending,
                    battery_before=battery,
                    battery_after=new_battery,
                    usd_cost=rng.randint(4, 12)
                )

                if completed_at is not None:

                    battery = new_battery

                    add_event(
                        lock_id,
                        "Battery Reading",
                        "Success",
                        completed_at,
                        battery=battery,
                        description="Battery replaced"
                    )

        asset_updates.append({
            "lock_id": lock_id,
            "battery_level": battery,
            "bridge_status": "Online"
        })

    print("Battery history generated")


# --------------------------------------------------
# Bridge connectivity and maintenance
# --------------------------------------------------

def generate_bridge_history(locks):

    print("\nGENERATING BRIDGE HISTORY")

    bridges = defaultdict(list)

    for lock in locks:

        key = (
            lock["physical_property_id"],
            lock["bridge_code"]
        )

        bridges[key].append(lock)

    bridge_keys = sorted(bridges)

    offline_bridges = set(rng.sample(
        bridge_keys,
        max(1, round(len(bridge_keys) * 0.05))
    ))

    final_status = {}

    for key in bridge_keys:

        members = bridges[key]

        representative = members[0]

        for lock in members:

            add_event(
                lock["lock_id"],
                "Bridge Online",
                "Success",
                START + timedelta(hours=8),
                description="Initial connectivity snapshot"
            )

        # Non-overlapping historical outage periods
        periods = [
            (10, 80),
            (95, 165),
            (180, 250),
            (265, 345)
        ]

        selected = sorted(rng.sample(
            periods,
            rng.randint(1, 3)
        ))

        for lower, upper in selected:

            reported = START + timedelta(
                days=rng.randint(lower, upper),
                hours=10
            )

            for lock in members:

                add_event(
                    lock["lock_id"],
                    "Bridge Offline",
                    "Failure",
                    reported,
                    failure="Connectivity Lost",
                    description="Synthetic bridge outage"
                )

            # One ticket per bridge incident, not per lock
            completed = add_ticket(
                lock_id=representative["lock_id"],
                currency=representative[
                    "currency_code"
                ].strip(),
                maintenance_type="Bridge Troubleshooting",
                category="Reactive",
                priority="High",
                reported_at=reported,
                sla_minutes=120,
                department="Engineering",
                usd_cost=rng.randint(10, 45)
            )

            for lock in members:

                add_event(
                    lock["lock_id"],
                    "Bridge Online",
                    "Success",
                    completed,
                    description="Connectivity restored"
                )

        is_offline = key in offline_bridges

        if is_offline:

            reported = datetime.combine(
                END_DATE,
                datetime.min.time(),
                tzinfo=UTC
            ) + timedelta(hours=16)

            for lock in members:

                add_event(
                    lock["lock_id"],
                    "Bridge Offline",
                    "Failure",
                    reported,
                    failure="Connectivity Lost",
                    description="Unresolved bridge outage"
                )

            add_ticket(
                lock_id=representative["lock_id"],
                currency=representative[
                    "currency_code"
                ].strip(),
                maintenance_type="Bridge Troubleshooting",
                category="Reactive",
                priority="Critical",
                reported_at=reported,
                sla_minutes=120,
                department="Engineering",
                pending=True
            )

        for lock in members:

            final_status[lock["lock_id"]] = (
                "Offline" if is_offline
                else "Online"
            )

    for asset in asset_updates:

        lock_id = asset["lock_id"]

        asset["bridge_status"] = final_status[lock_id]

        asset["last_telemetry_at"] = latest_event[
            lock_id
        ]

        asset["last_maintenance_at"] = (
            latest_maintenance.get(lock_id)
        )

    print(f"Total bridges: {len(bridges):,}")
    print(f"Offline bridges: {len(offline_bridges):,}")


# --------------------------------------------------
# Database validation
# --------------------------------------------------

def validate_database(conn):

    print("\nDATABASE VALIDATION")

    checks = {

        "Event count": (
            """
            SELECT COUNT(*)
            FROM staypulse.smart_lock_events
            """,
            len(events)
        ),

        "Maintenance count": (
            """
            SELECT COUNT(*)
            FROM staypulse.smart_lock_maintenance
            """,
            len(tickets)
        ),

        "Lock master preserved": (
            """
            SELECT COUNT(*)
            FROM staypulse.smart_locks
            """,
            676
        ),

        "Invalid maintenance timelines": (
            """
            SELECT COUNT(*)
            FROM staypulse.smart_lock_maintenance
            WHERE assigned_at < reported_at
            OR completed_at < reported_at
            OR completed_at < assigned_at
            OR (
                maintenance_status = 'Completed'
                AND completed_at IS NULL
            )
            OR (
                maintenance_status <> 'Completed'
                AND completed_at IS NOT NULL
            )
            """,
            0
        ),

        "Battery snapshot mismatch": (
            """
            WITH latest AS (
                SELECT DISTINCT ON (lock_id)
                    lock_id, battery_level
                FROM staypulse.smart_lock_events
                WHERE event_type = 'Battery Reading'
                ORDER BY
                    lock_id,
                    event_at DESC,
                    lock_event_id DESC
            )
            SELECT COUNT(*)
            FROM staypulse.smart_locks l
            LEFT JOIN latest e USING (lock_id)
            WHERE l.battery_level
                IS DISTINCT FROM e.battery_level
            """,
            0
        ),

        "Bridge snapshot mismatch": (
            """
            WITH latest AS (
                SELECT DISTINCT ON (lock_id)
                    lock_id,
                    CASE
                        WHEN event_type = 'Bridge Online'
                        THEN 'Online'
                        ELSE 'Offline'
                    END AS bridge_status
                FROM staypulse.smart_lock_events
                WHERE event_type IN (
                    'Bridge Online',
                    'Bridge Offline'
                )
                ORDER BY
                    lock_id,
                    event_at DESC,
                    lock_event_id DESC
            )
            SELECT COUNT(*)
            FROM staypulse.smart_locks l
            LEFT JOIN latest e USING (lock_id)
            WHERE l.bridge_status
                IS DISTINCT FROM e.bridge_status
            """,
            0
        ),

        "Telemetry timestamp mismatch": (
            """
            WITH latest AS (
                SELECT
                    lock_id,
                    MAX(event_at) AS event_at
                FROM staypulse.smart_lock_events
                GROUP BY lock_id
            )
            SELECT COUNT(*)
            FROM staypulse.smart_locks l
            LEFT JOIN latest e USING (lock_id)
            WHERE l.last_telemetry_at
                IS DISTINCT FROM e.event_at
            """,
            0
        ),

        "Maintenance timestamp mismatch": (
            """
            WITH latest AS (
                SELECT
                    lock_id,
                    MAX(completed_at) AS completed_at
                FROM staypulse.smart_lock_maintenance
                GROUP BY lock_id
            )
            SELECT COUNT(*)
            FROM staypulse.smart_locks l
            LEFT JOIN latest m USING (lock_id)
            WHERE l.last_maintenance_at
                IS DISTINCT FROM m.completed_at
            """,
            0
        ),

        "Missing maintenance FX rates": (
            """
            SELECT COUNT(*)
            FROM staypulse.smart_lock_maintenance m
            WHERE m.maintenance_cost > 0
            AND NOT EXISTS (
                SELECT 1
                FROM staypulse.exchange_rates e
                WHERE e.currency_code = m.currency_code
                AND e.rate_date = CAST(
                    m.reported_at AT TIME ZONE 'UTC'
                    AS date
                )
            )
            """,
            0
        )
    }

    for name, (query, expected) in checks.items():

        actual = conn.execute(
            text(query)
        ).scalar_one()

        if actual != expected:
            raise ValueError(
                f"{name}: FAILED | {actual}"
            )

        print(f"{name}: PASSED")


# --------------------------------------------------
# Final KPI report
# --------------------------------------------------

def print_summary(conn):

    print("\nSMART LOCK HEALTH")

    result = conn.execute(text("""
        SELECT
            COUNT(*) AS total_locks,
            COUNT(*) FILTER (
                WHERE operational_status = 'Live'
            ) AS live_locks,
            COUNT(*) FILTER (
                WHERE battery_level <= 10
            ) AS critical_battery,
            COUNT(*) FILTER (
                WHERE battery_level BETWEEN 11 AND 20
            ) AS low_battery,
            ROUND(AVG(battery_level), 2) AS avg_battery,
            COUNT(*) FILTER (
                WHERE bridge_status = 'Offline'
            ) AS offline_locks,
            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE bridge_status = 'Online'
                ) / NULLIF(COUNT(*), 0),
                2
            ) AS connectivity_pct
        FROM staypulse.smart_locks
    """)).mappings().one()

    for key, value in result.items():
        print(f"{key}: {value}")

    print("\nMAINTENANCE KPIs")

    result = conn.execute(text("""
        SELECT
            COUNT(*) AS total_tickets,

            COUNT(*) FILTER (
                WHERE maintenance_status = 'Completed'
            ) AS completed_tickets,

            COUNT(*) FILTER (
                WHERE maintenance_status = 'Open'
            ) AS open_tickets,

            COUNT(*) FILTER (
                WHERE maintenance_status = 'In Progress'
            ) AS in_progress_tickets,

            COUNT(*) FILTER (
                WHERE maintenance_status IN (
                    'Open', 'In Progress'
                )
                AND reported_at
                    + sla_minutes * INTERVAL '1 minute'
                    < :cutoff
            ) AS overdue_tickets,

            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE maintenance_status = 'Completed'
                ) / NULLIF(COUNT(*), 0),
                2
            ) AS closure_rate_pct,

            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE maintenance_status = 'Completed'
                    AND completed_at <= reported_at
                        + sla_minutes * INTERVAL '1 minute'
                )
                / NULLIF(
                    COUNT(*) FILTER (
                        WHERE maintenance_status = 'Completed'
                    ), 0
                ),
                2
            ) AS sla_compliance_pct

        FROM staypulse.smart_lock_maintenance
    """), {
        "cutoff": CUTOFF
    }).mappings().one()

    for key, value in result.items():
        print(f"{key}: {value}")

    print("\nMAINTENANCE COST USD")

    cost = conn.execute(text("""
        SELECT ROUND(
            COALESCE(SUM(
                m.maintenance_cost * e.usd_conversion_rate
            ), 0),
            2
        )
        FROM staypulse.smart_lock_maintenance m
        JOIN staypulse.exchange_rates e
            ON e.currency_code = m.currency_code
            AND e.rate_date = CAST(
                m.reported_at AT TIME ZONE 'UTC'
                AS date
            )
    """)).scalar_one()

    print(f"Total cost USD: {cost}")

    print("\nFINAL TABLE COUNTS")

    for table in [
        "smart_locks",
        "smart_lock_events",
        "smart_lock_maintenance"
    ]:

        count = conn.execute(text(
            f"SELECT COUNT(*) FROM staypulse.{table}"
        )).scalar_one()

        print(f"{table}: {count:,}")


# --------------------------------------------------
# Main pipeline
# --------------------------------------------------

def main():

    print("=" * 65)
    print("STAYPULSE V2 - SMART LOCKS & MAINTENANCE REBUILD")
    print("=" * 65)

    print("Environment: DEVELOPMENT")
    print(f"Database: {url.database}")
    print(f"Host: {url.host}")

    with engine.connect() as conn:

        preflight(conn)

        locks = read_data(conn)

        print("\nEXISTING DATA")

        for table in [
            "smart_lock_events",
            "smart_lock_maintenance"
        ]:

            count = conn.execute(text(
                f"SELECT COUNT(*) FROM staypulse.{table}"
            )).scalar_one()

            print(f"{table}: {count:,}")

    generate_battery_history(locks)

    generate_bridge_history(locks)

    print("\nGENERATION SUMMARY")
    print(f"Events: {len(events):,}")
    print(f"Maintenance tickets: {len(tickets):,}")

    confirmation = input(
        "\nType REBUILD-SMART-LOCKS-V2 to continue: "
    )

    if confirmation != "REBUILD-SMART-LOCKS-V2":
        print("Operation cancelled.")
        return

    with engine.begin() as conn:

        preflight(conn)

        conn.execute(text("""
            DELETE FROM staypulse.smart_lock_maintenance
        """))

        conn.execute(text("""
            DELETE FROM staypulse.smart_lock_events
        """))

        print("\nExisting event and maintenance data cleared")

        print("\nSTEP 1: LOAD SMART LOCK EVENTS")

        bulk_insert(
            conn,
            "smart_lock_events",
            events
        )

        print("\nSTEP 2: LOAD MAINTENANCE TICKETS")

        bulk_insert(
            conn,
            "smart_lock_maintenance",
            tickets
        )

        print("\nSTEP 3: UPDATE LOCK MASTER")

        conn.execute(text("""
            UPDATE staypulse.smart_locks
            SET
                battery_level = :battery_level,
                bridge_status = :bridge_status,
                last_telemetry_at = :last_telemetry_at,
                last_maintenance_at = :last_maintenance_at
            WHERE lock_id = :lock_id
        """), asset_updates)

        validate_database(conn)

        print("\nALL DATABASE VALIDATIONS PASSED")

        print_summary(conn)

    print("\nTransaction committed successfully.")
    print("=" * 65)
    print("SMART LOCKS & MAINTENANCE REBUILD COMPLETED")
    print("=" * 65)


if __name__ == "__main__":
    try:
        main()
    finally:
        engine.dispose()
