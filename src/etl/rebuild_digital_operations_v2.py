
"""
StayPulse V2 - Digital Adoption and Guest Communications.

Development database only.
Synthetic events; no real messages are sent.
"""

import os
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_generation.config import END_DATE


# =====================================================
# 1. CONFIGURATION
# =====================================================

EXPECTED_HOST = (
    "ep-fancy-frog-bionxizr.c-5."
    "ap-southeast-1.aws.neon.tech"
)

url = make_url(os.environ["DATABASE_URL_V2"])

if url.host != EXPECTED_HOST:
    raise RuntimeError("Unsafe database endpoint.")

if url.database != "staypulse_db":
    raise RuntimeError("Incorrect database name.")

engine = create_engine(
    url.set(drivername="postgresql+psycopg"),
    pool_pre_ping=True
)

PARAMS = {"end_date": END_DATE}


def execute(conn, query):

    return conn.execute(text(query), PARAMS)


def scalar(conn, query):

    return execute(conn, query).scalar_one()


def show(conn, title, query):

    print("\n" + title)

    result = pd.read_sql(
        text(query),
        conn,
        params=PARAMS
    )

    print(result.to_string(index=False))


# =====================================================
# 2. PRE-EXECUTION VALIDATION
# =====================================================

def preflight(conn):

    expected = {
        "bookings": 71196,
        "payments": 89509,
        "reviews": 23154
    }

    for table, target in expected.items():

        count = scalar(conn, f"""
            SELECT COUNT(*)
            FROM staypulse.{table}
        """)

        if count != target:
            raise RuntimeError(
                f"Unexpected {table} count: {count}"
            )

        print(f"{table}: PASSED")

    for table in [
        "checkin_events",
        "guest_communications"
    ]:

        count = scalar(conn, f"""
            SELECT COUNT(*)
            FROM staypulse.{table}
        """)

        if count != 0:
            raise RuntimeError(
                f"{table} is not empty."
            )

    channels = scalar(conn, """
        SELECT COUNT(*)
        FROM staypulse.communication_channels

        WHERE is_active

        AND UPPER(channel_code) IN (
            'WHATSAPP',
            'EMAIL',
            'SMS'
        )
    """)

    if channels != 3:
        raise RuntimeError(
            "Required communication channels missing."
        )

    print("Digital operations tables: PASSED")
    print("Communication channels: PASSED")


# =====================================================
# 3. DIGITAL CHECK-IN PLAN
# =====================================================

def create_digital_plan(conn):

    execute(conn, """
        CREATE TEMP TABLE sp_digital_plan_v2
        ON COMMIT DROP AS

        WITH base AS (

            SELECT

                b.*,

                p.physical_property_id,

                pp.smart_lock_enabled,

                s.source_code,

                (
                    b.checkin_date
                    + pp.standard_checkin_time

                ) AT TIME ZONE c.timezone
                    AS scheduled,

                (
                    b.checkout_date
                    + pp.standard_checkout_time

                ) AT TIME ZONE c.timezone
                    AS expiry,

                CASE

                    WHEN NOT pp.smart_lock_enabled

                    THEN 'Property not enabled'

                    WHEN s.source_code = 'OBA'

                    THEN 'OBA'

                    WHEN b.checkout_date
                        - b.checkin_date >= 15

                    AND s.source_code IN (

                        'WEBSITE',
                        'APP',
                        'CALL',
                        'WALKIN',
                        'TA',
                        'PROMOTER'

                    )

                    THEN 'Long stay'

                END AS excluded,

                paid.paid_at

            FROM staypulse.bookings b

            JOIN staypulse.properties p
                USING (property_id)

            JOIN staypulse.physical_properties pp
                USING (physical_property_id)

            JOIN staypulse.cities c
                USING (city_id)

            JOIN staypulse.booking_sources s
                USING (booking_source_id)

            JOIN staypulse.booking_statuses st
                USING (booking_status_id)

            LEFT JOIN LATERAL (

                SELECT MIN(q.transaction_at)
                    AS paid_at

                FROM (

                    SELECT

                        x.transaction_at,

                        SUM(

                            CASE

                                WHEN x.transaction_type =
                                    'Payment'

                                THEN x.amount

                                ELSE -x.amount

                            END

                        ) OVER (

                            ORDER BY
                                x.transaction_at,
                                x.payment_id

                            ROWS BETWEEN
                                UNBOUNDED PRECEDING
                                AND CURRENT ROW

                        ) AS cumulative_paid

                    FROM staypulse.payments x

                    WHERE x.booking_id = b.booking_id

                    AND x.transaction_status =
                        'Successful'

                    AND x.transaction_at <=
                        b.actual_checkin_at

                ) q

                WHERE q.cumulative_paid >=
                    b.total_booking_value

            ) paid ON TRUE

            WHERE st.status_code IN (

                'CHECKED_IN',
                'CHECKED_OUT'

            )

            AND b.actual_checkin_at IS NOT NULL

        ),

        link_stage AS (

            SELECT

                *,

                CASE

                    WHEN excluded IS NULL

                    AND GREATEST(

                        booking_created_at,

                        scheduled - INTERVAL '48 hours'

                    ) < actual_checkin_at

                    THEN GREATEST(

                        booking_created_at,

                        scheduled - INTERVAL '48 hours'

                    )

                END AS link_at

            FROM base

        ),

        form_stage AS (

            SELECT

                *,

                CASE

                    WHEN link_at IS NOT NULL

                    AND mod(booking_id, 25) <> 0

                    AND link_at + INTERVAL '2 minutes'
                        < actual_checkin_at

                    THEN link_at + INTERVAL '2 minutes'

                END AS form_at

            FROM link_stage

        ),

        details_stage AS (

            SELECT

                *,

                CASE

                    WHEN form_at IS NOT NULL

                    AND link_at + INTERVAL '5 minutes'
                        < actual_checkin_at

                    THEN link_at + INTERVAL '5 minutes'

                END AS details_at

            FROM form_stage

        ),

        identity_stage AS (

            SELECT

                *,

                CASE

                    WHEN details_at IS NOT NULL

                    AND mod(booking_id, 35) <> 0

                    AND link_at + INTERVAL '10 minutes'
                        < actual_checkin_at

                    THEN link_at + INTERVAL '10 minutes'

                END AS identity_at

            FROM details_stage

        ),

        verification_stage AS (

            SELECT

                *,

                CASE

                    WHEN identity_at IS NOT NULL

                    AND paid_at IS NOT NULL

                    AND GREATEST(

                        identity_at,
                        paid_at

                    ) <= actual_checkin_at

                    THEN GREATEST(

                        identity_at,
                        paid_at

                    )

                END AS payment_at,

                CASE

                    WHEN identity_at IS NOT NULL

                    AND link_at + INTERVAL '15 minutes'
                        < actual_checkin_at

                    THEN link_at + INTERVAL '15 minutes'

                END AS terms_at

            FROM identity_stage

        ),

        completion_stage AS (

            SELECT

                *,

                CASE

                    WHEN identity_at IS NOT NULL

                    AND payment_at IS NOT NULL

                    AND terms_at IS NOT NULL

                    AND mod(booking_id, 50) <> 0

                    AND GREATEST(

                        link_at + INTERVAL '20 minutes',
                        payment_at,
                        terms_at

                    ) < actual_checkin_at

                    THEN GREATEST(

                        link_at + INTERVAL '20 minutes',
                        payment_at,
                        terms_at

                    )

                END AS completed_at

            FROM verification_stage

        )

        SELECT

            *,

            CASE

                WHEN completed_at IS NOT NULL

                THEN GREATEST(

                    completed_at,

                    scheduled - INTERVAL '2 hours'

                )

            END AS code_shared_at

        FROM completion_stage
    """)

    count = scalar(conn, """
        SELECT COUNT(*)
        FROM sp_digital_plan_v2
    """)

    print(f"Digital check-in plan: {count:,} events")


# =====================================================
# 4. GENERATE DIGITAL CHECK-IN EVENTS
# =====================================================

def generate_checkin_events(conn):

    result = execute(conn, """
        INSERT INTO staypulse.checkin_events (

            booking_id,
            event_sequence,
            event_type,
            scheduled_checkin_at,
            is_eligible,
            exclusion_reason,

            link_sent_at,
            form_started_at,
            guest_details_completed_at,
            identity_verified_at,
            payment_verified_at,
            terms_accepted_at,

            precheckin_completed_at,
            access_code_generated_at,
            access_code_shared_at,
            access_valid_from,
            access_valid_until,

            actual_checkin_at,
            checkin_method,
            failure_reason

        )

        SELECT

            booking_id,
            1,
            'Initial',
            scheduled,

            excluded IS NULL,
            excluded,

            link_at,
            form_at,
            details_at,
            identity_at,
            payment_at,
            terms_at,

            completed_at,
            completed_at,
            code_shared_at,

            CASE

                WHEN completed_at IS NOT NULL

                THEN LEAST(
                    scheduled,
                    actual_checkin_at
                )

            END,

            CASE

                WHEN completed_at IS NOT NULL

                THEN GREATEST(

                    expiry,

                    actual_checkin_at
                        + INTERVAL '1 minute'

                )

            END,

            actual_checkin_at,

            CASE

                WHEN completed_at IS NOT NULL

                AND mod(booking_id, 37) = 0

                THEN 'Alternative Access'

                WHEN completed_at IS NOT NULL

                THEN 'Digital'

                ELSE 'Reception'

            END,

            CASE

                WHEN excluded IS NOT NULL

                THEN NULL

                WHEN link_at IS NULL

                THEN 'Link not sent before arrival'

                WHEN form_at IS NULL

                THEN 'Guest did not start pre-check-in'

                WHEN identity_at IS NULL

                THEN 'Identity verification incomplete'

                WHEN payment_at IS NULL

                OR payment_at >= actual_checkin_at

                THEN 'Payment not verified before arrival'

                WHEN completed_at IS NULL

                THEN 'Incomplete pre-check-in'

                WHEN mod(booking_id, 37) = 0

                THEN 'Synthetic lock access failure'

            END

        FROM sp_digital_plan_v2
    """)

    print(
        f"Check-in events generated: "
        f"{result.rowcount:,}"
    )


# =====================================================
# 5. GUEST COMMUNICATIONS
# =====================================================

def generate_communications(conn):

    result = execute(conn, """
        WITH message_events AS (

            SELECT

                checkin_event_id,
                booking_id,

                link_sent_at AS event_at,

                'LINK' AS event_code,

                'Synthetic pre-check-in invitation'
                    AS message_content,

                7 AS event_salt

            FROM staypulse.checkin_events

            WHERE link_sent_at IS NOT NULL

            UNION ALL

            SELECT

                checkin_event_id,
                booking_id,

                access_code_shared_at,

                'ACCESS',

                'Synthetic access-code notification',

                31

            FROM staypulse.checkin_events

            WHERE access_code_shared_at IS NOT NULL

        ),

        channel_plan AS (

            SELECT

                e.*,
                c.channel_id,

                UPPER(c.channel_code) AS channel_code,

                mod(

                    e.booking_id * 17

                    + c.channel_id * 13

                    + e.event_salt,

                    100

                ) AS delivery_bucket

            FROM message_events e

            CROSS JOIN staypulse.communication_channels c

            WHERE c.is_active

            AND UPPER(c.channel_code) IN (

                'WHATSAPP',
                'EMAIL',
                'SMS'

            )

        ),

        delivery_plan AS (

            SELECT

                *,

                CASE

                    WHEN delivery_bucket < 5

                    THEN NULL

                    ELSE event_at + (

                        1 + mod(delivery_bucket, 9)

                        + CASE

                            WHEN delivery_bucket < 12

                            THEN 5

                            ELSE 0

                        END

                    ) * INTERVAL '1 minute'

                END AS delivered_time,

                CASE

                    WHEN delivery_bucket < 5

                    THEN 2

                    WHEN delivery_bucket < 12

                    THEN 1

                    ELSE 0

                END AS retries

            FROM channel_plan

        ),

        read_plan AS (

            SELECT

                *,

                CASE

                    WHEN delivered_time IS NOT NULL

                    AND channel_code IN (
                        'WHATSAPP',
                        'EMAIL'
                    )

                    AND mod(

                        booking_id + channel_id,
                        5

                    ) <> 0

                    THEN delivered_time + (

                        1 + mod(booking_id, 120)

                    ) * INTERVAL '1 minute'

                END AS proposed_read_at

            FROM delivery_plan

        ),

        final_plan AS (

            SELECT

                *,

                CASE

                    WHEN proposed_read_at <
                        CAST(:end_date AS date)
                        + INTERVAL '1 day'

                    THEN proposed_read_at

                END AS final_read_at

            FROM read_plan

        )

        INSERT INTO staypulse.guest_communications (

            booking_id,
            checkin_event_id,
            channel_id,

            message_reference,
            idempotency_key,

            communication_direction,
            sender_type,
            message_content,

            scheduled_at,
            sent_at,
            delivered_at,
            read_at,

            delivery_status,
            failure_reason,
            retry_count,

            created_at,
            updated_at

        )

        SELECT

            booking_id,
            checkin_event_id,
            channel_id,

            'SP-V2-' || event_code
                || '-' || checkin_event_id
                || '-' || channel_id,

            'SP-V2-' || event_code
                || '-' || checkin_event_id
                || '-' || channel_id,

            'Outbound',
            'System',
            message_content,

            event_at,
            event_at,
            delivered_time,
            final_read_at,

            CASE

                WHEN delivered_time IS NULL

                THEN 'Failed'

                ELSE 'Delivered'

            END,

            CASE

                WHEN delivered_time IS NULL

                THEN 'Synthetic delivery failure'

            END,

            retries,

            event_at,

            GREATEST(

                event_at,

                COALESCE(
                    delivered_time,
                    event_at
                ),

                COALESCE(
                    final_read_at,
                    event_at
                )

            )

        FROM final_plan
    """)

    print(
        f"Guest communications generated: "
        f"{result.rowcount:,}"
    )


# =====================================================
# 6. DATA QUALITY VALIDATION
# =====================================================

def validate_digital_operations(conn):

    checks = {

        "Check-in plan reconciliation": """

            SELECT ABS(

                (SELECT COUNT(*)
                 FROM sp_digital_plan_v2)

                -

                (SELECT COUNT(*)
                 FROM staypulse.checkin_events)

            )
        """,

        "Excluded events with completed pre-check-in": """

            SELECT COUNT(*)

            FROM staypulse.checkin_events

            WHERE NOT is_eligible

            AND precheckin_completed_at IS NOT NULL
        """,

        "Completed events missing payment or identity": """

            SELECT COUNT(*)

            FROM staypulse.checkin_events

            WHERE precheckin_completed_at IS NOT NULL

            AND (

                payment_verified_at IS NULL

                OR identity_verified_at IS NULL

                OR terms_accepted_at IS NULL

            )
        """,

        "Invalid pre-check-in completion timing": """

            SELECT COUNT(*)

            FROM staypulse.checkin_events

            WHERE precheckin_completed_at >=
                actual_checkin_at

            OR precheckin_completed_at <
                payment_verified_at

            OR precheckin_completed_at <
                identity_verified_at
        """,

        "Invalid access-code sharing": """

            SELECT COUNT(*)

            FROM staypulse.checkin_events

            WHERE access_code_shared_at IS NOT NULL

            AND (

                precheckin_completed_at IS NULL

                OR access_code_shared_at <
                    precheckin_completed_at

                OR access_code_shared_at >
                    actual_checkin_at

            )
        """,

        "Access code shared too early": """

            SELECT COUNT(*)

            FROM staypulse.checkin_events

            WHERE access_code_shared_at <

                scheduled_checkin_at
                    - INTERVAL '2 hours'
        """,

        "Communication booking mismatch": """

            SELECT COUNT(*)

            FROM staypulse.guest_communications c

            JOIN staypulse.checkin_events e
                USING (checkin_event_id)

            WHERE c.booking_id <> e.booking_id
        """,

        "Duplicate communication references": """

            SELECT COUNT(*)

            FROM (

                SELECT idempotency_key

                FROM staypulse.guest_communications

                GROUP BY idempotency_key

                HAVING COUNT(*) > 1

            ) duplicates
        """,

        "Invalid delivery status": """

            SELECT COUNT(*)

            FROM staypulse.guest_communications

            WHERE (

                delivery_status = 'Delivered'

                AND delivered_at IS NULL

            )

            OR (

                delivery_status = 'Failed'

                AND delivered_at IS NOT NULL

            )
        """,

        "Invalid communication timeline": """

            SELECT COUNT(*)

            FROM staypulse.guest_communications

            WHERE delivered_at < sent_at

            OR read_at < delivered_at

            OR (

                delivery_status = 'Failed'

                AND read_at IS NOT NULL

            )
        """,

        "Communication volume reconciliation": """

            SELECT ABS(

                (SELECT COUNT(*)
                 FROM staypulse.guest_communications)

                -

                (

                    SELECT

                        3 * (

                            COUNT(link_sent_at)

                            +

                            COUNT(access_code_shared_at)

                        )

                    FROM staypulse.checkin_events

                )

            )
        """

    }

    print("\nDIGITAL OPERATIONS VALIDATION")

    for name, query in checks.items():

        errors = scalar(conn, query)

        if errors:

            raise RuntimeError(
                f"{name}: FAILED ({errors})"
            )

        print(f"{name}: PASSED")

    print("\nALL DIGITAL OPERATIONS VALIDATIONS PASSED")


# =====================================================
# 7. KPI REPORTING
# =====================================================

def print_summary(conn):

    show(conn, "DIGITAL ADOPTION SUMMARY", """

        SELECT

            COUNT(*) AS total_events,

            COUNT(*) FILTER (
                WHERE is_eligible
            ) AS eligible_events,

            COUNT(*) FILTER (
                WHERE NOT is_eligible
            ) AS excluded_events,

            COUNT(link_sent_at)
                AS links_sent,

            COUNT(form_started_at)
                AS forms_started,

            COUNT(identity_verified_at)
                AS identity_verified,

            COUNT(payment_verified_at)
                AS payments_verified,

            COUNT(precheckin_completed_at)
                AS completed_precheckins,

            COUNT(access_code_shared_at)
                AS access_codes_shared,

            ROUND(

                100.0 * COUNT(precheckin_completed_at)

                / NULLIF(

                    COUNT(*) FILTER (
                        WHERE is_eligible
                    ),

                    0

                ),

                2

            ) AS digital_adoption_pct

        FROM staypulse.checkin_events
    """)

    show(conn, "CHECK-IN FAILURE REASONS", """

        SELECT

            failure_reason,

            COUNT(*) AS events

        FROM staypulse.checkin_events

        WHERE failure_reason IS NOT NULL

        GROUP BY failure_reason

        ORDER BY events DESC
    """)

    show(conn, "COMMUNICATION PERFORMANCE", """

        SELECT

            COUNT(*) AS total_messages,

            COUNT(delivered_at)
                AS delivered_messages,

            COUNT(*) FILTER (

                WHERE delivery_status = 'Failed'

            ) AS failed_messages,

            COUNT(read_at)
                AS read_messages,

            SUM(retry_count)
                AS total_retries,

            ROUND(

                100.0 * COUNT(delivered_at)

                / NULLIF(COUNT(*), 0),

                2

            ) AS delivery_rate_pct,

            ROUND(

                100.0 * COUNT(read_at)

                / NULLIF(COUNT(delivered_at), 0),

                2

            ) AS read_rate_pct,

            ROUND(

                AVG(

                    EXTRACT(

                        EPOCH FROM (

                            delivered_at - sent_at

                        )

                    ) / 60

                )::numeric,

                2

            ) AS avg_delivery_minutes

        FROM staypulse.guest_communications
    """)

    show(conn, "CHANNEL LEVEL PERFORMANCE", """

        SELECT

            c.channel_name,

            COUNT(*) AS total_messages,

            COUNT(g.delivered_at)
                AS delivered_messages,

            COUNT(g.read_at)
                AS read_messages,

            ROUND(

                100.0 * COUNT(g.delivered_at)

                / NULLIF(COUNT(*), 0),

                2

            ) AS delivery_rate_pct

        FROM staypulse.guest_communications g

        JOIN staypulse.communication_channels c

            USING (channel_id)

        GROUP BY c.channel_name

        ORDER BY total_messages DESC
    """)

    show(conn, "COMMUNICATION DATE COVERAGE", """

        SELECT

            MIN(sent_at) AS first_message,

            MAX(sent_at) AS last_message,

            COUNT(DISTINCT sent_at::date)
                AS unique_message_dates

        FROM staypulse.guest_communications
    """)


# =====================================================
# 8. MAIN EXECUTION
# =====================================================

def main():

    print("=" * 65)

    print(
        "STAYPULSE V2 - DIGITAL OPERATIONS REBUILD"
    )

    print("=" * 65)

    print("Environment: DEVELOPMENT")
    print("Database:", url.database)
    print("Host:", url.host)

    with engine.connect() as conn:

        preflight(conn)

    confirmation = input(

        "\nType REBUILD-DIGITAL-V2 to continue: "

    )

    if confirmation != "REBUILD-DIGITAL-V2":

        print("Operation cancelled.")
        return

    with engine.begin() as conn:

        conn.execute(text(
            "SET LOCAL TIME ZONE 'UTC'"
        ))

        conn.execute(text("""

            LOCK TABLE

                staypulse.checkin_events,

                staypulse.guest_communications

            IN SHARE ROW EXCLUSIVE MODE

        """))

        preflight(conn)

        create_digital_plan(conn)

        generate_checkin_events(conn)

        generate_communications(conn)

        validate_digital_operations(conn)

        print_summary(conn)

        print("\nFINAL TABLE COUNTS")

        for table in [

            "checkin_events",

            "guest_communications"

        ]:

            count = scalar(conn, f"""

                SELECT COUNT(*)

                FROM staypulse.{table}

            """)

            print(f"{table}: {count:,}")

    print("\nTransaction committed successfully.")

    print("=" * 65)
    print("DIGITAL OPERATIONS REBUILD COMPLETED")
    print("=" * 65)


if __name__ == "__main__":

    try:

        main()

    finally:

        engine.dispose()
