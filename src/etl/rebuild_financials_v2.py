
"""
StayPulse V2 - Financial Data Rebuild

Generates synthetic payments, refunds, chargebacks,
ancillary revenue and extended FX coverage.

Development database only.
"""

import os
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


# =====================================================
# 1. CONFIGURATION
# =====================================================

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
    raise RuntimeError("Incorrect database name.")

engine = create_engine(
    url.set(drivername="postgresql+psycopg"),
    pool_pre_ping=True
)

PARAMS = {
    "start_date": START_DATE,
    "end_date": END_DATE
}


# =====================================================
# 2. HELPER FUNCTIONS
# =====================================================

def execute(conn, sql):

    return conn.execute(
        text(sql),
        PARAMS
    )


def scalar(conn, sql):

    return execute(conn, sql).scalar_one()


def show(conn, title, query):

    print("\n" + title)

    result = pd.read_sql(
        text(query),
        conn,
        params=PARAMS
    )

    print(result.to_string(index=False))


# =====================================================
# 3. PRE-EXECUTION VALIDATION
# =====================================================

def preflight(conn):

    bookings = scalar(conn, """
        SELECT COUNT(*)
        FROM staypulse.bookings
    """)

    occupied = scalar(conn, """
        SELECT SUM(urn)
        FROM staypulse.physical_property_inventory_daily
    """)

    payments = scalar(conn, """
        SELECT COUNT(*)
        FROM staypulse.payments
    """)

    ancillary = scalar(conn, """
        SELECT COUNT(*)
        FROM staypulse.ancillary_revenue
    """)

    if bookings != 71196:
        raise RuntimeError(
            "Unexpected booking count."
        )

    if occupied != 251373:
        raise RuntimeError(
            "Unexpected occupied room nights."
        )

    if payments != 0 or ancillary != 0:
        raise RuntimeError(
            "Financial tables are not empty. "
            "Rebuild stopped to avoid duplicate data."
        )

    payment_types = scalar(conn, """
        SELECT COUNT(*)
        FROM staypulse.payment_types
        WHERE is_active
        AND payment_code IN (
            'CASH',
            'CREDIT_CARD',
            'DEBIT_CARD',
            'PAYMENT_LINK'
        )
    """)

    if payment_types != 4:
        raise RuntimeError(
            "Required payment types are missing."
        )

    categories = scalar(conn, """
        SELECT COUNT(*)
        FROM staypulse.revenue_categories
        WHERE is_active
        AND category_code IN (
            'BREAKFAST',
            'LAUNDRY',
            'ROOM_SERVICE',
            'CANCELLATION',
            'NO_SHOW'
        )
    """)

    if categories != 5:
        raise RuntimeError(
            "Required revenue categories are missing."
        )

    print("Booking count: PASSED")
    print("Occupancy reconciliation: PASSED")
    print("Empty financial tables: PASSED")
    print("Payment reference data: PASSED")
    print("Revenue reference data: PASSED")


# =====================================================
# 4. BUILD FINANCIAL PLAN
# =====================================================

def create_financial_plan(conn):

    execute(conn, """
        CREATE TEMP TABLE sp_financial_plan_v2
        ON COMMIT DROP AS

        WITH base AS (

            SELECT
                b.*,
                s.status_code,
                p.physical_property_id,

                CASE

                    WHEN s.status_code = 'CHECKED_OUT'
                    THEN 1.00

                    WHEN s.status_code = 'CHECKED_IN'
                    THEN CASE
                        WHEN mod(b.booking_id, 3) = 0
                        THEN 0.50
                        ELSE 1.00
                    END

                    WHEN s.status_code = 'CONFIRMED'
                    THEN CASE
                        WHEN mod(b.booking_id, 3) = 0
                        THEN 0.00
                        WHEN mod(b.booking_id, 3) = 1
                        THEN 0.50
                        ELSE 1.00
                    END

                    WHEN s.status_code = 'CANCELLED'
                    THEN CASE
                        WHEN mod(b.booking_id, 4) = 0
                        THEN 0.00
                        ELSE 0.50
                    END

                    WHEN s.status_code = 'NO_SHOW'
                    THEN CASE
                        WHEN mod(b.booking_id, 3) = 0
                        THEN 0.00
                        ELSE 0.50
                    END

                    ELSE 0.00

                END AS paid_fraction

            FROM staypulse.bookings b

            JOIN staypulse.booking_statuses s
                USING (booking_status_id)

            JOIN staypulse.properties p
                USING (property_id)

        ),

        planned AS (

            SELECT
                *,

                ROUND(
                    total_booking_value
                    * paid_fraction,
                    2
                ) AS planned_collection,

                (
                    status_code IN (
                        'CHECKED_OUT',
                        'CHECKED_IN'
                    )
                    AND paid_fraction = 1
                    AND mod(booking_id, 4) = 0
                ) AS split_payment

            FROM base

        )

        SELECT
            *,

            CASE
                WHEN split_payment
                THEN ROUND(
                    planned_collection * 0.50,
                    2
                )
                ELSE planned_collection
            END AS first_payment,

            CASE
                WHEN split_payment
                THEN planned_collection
                    - ROUND(
                        planned_collection * 0.50,
                        2
                    )
                ELSE 0
            END AS second_payment

        FROM planned
    """)

    print("Financial payment plan created.")


# =====================================================
# 5. SUCCESSFUL PAYMENT TRANSACTIONS
# =====================================================

def generate_payments(conn):

    result = execute(conn, """
        WITH payment_plan AS (

            SELECT
                booking_id,
                currency_code,
                first_payment AS amount,

                'SP-V2-P1-' || booking_id
                    AS transaction_reference,

                CASE
                    WHEN mod(booking_id, 4) = 1
                    THEN 'CREDIT_CARD'
                    WHEN mod(booking_id, 4) = 2
                    THEN 'DEBIT_CARD'
                    ELSE 'PAYMENT_LINK'
                END AS payment_code,

                booking_created_at AS transaction_at,

                'Synthetic initial payment'
                    AS remarks

            FROM sp_financial_plan_v2

            UNION ALL

            SELECT
                booking_id,
                currency_code,
                second_payment AS amount,

                'SP-V2-P2-' || booking_id
                    AS transaction_reference,

                CASE
                    WHEN mod(booking_id, 3) = 0
                    THEN 'CASH'
                    ELSE 'CREDIT_CARD'
                END AS payment_code,

                COALESCE(
                    actual_checkin_at,
                    booking_created_at
                ) AS transaction_at,

                'Synthetic balance settlement'
                    AS remarks

            FROM sp_financial_plan_v2

        )

        INSERT INTO staypulse.payments (
            booking_id,
            payment_type_id,
            transaction_reference,
            transaction_type,
            transaction_status,
            amount,
            currency_code,
            transaction_at,
            remarks
        )

        SELECT
            p.booking_id,
            t.payment_type_id,
            p.transaction_reference,
            'Payment',
            'Successful',
            p.amount,
            p.currency_code,
            p.transaction_at,
            p.remarks

        FROM payment_plan p

        JOIN staypulse.payment_types t
            ON p.payment_code = t.payment_code

        WHERE p.amount > 0
    """)

    print(
        f"Successful payments generated: "
        f"{result.rowcount:,}"
    )


# =====================================================
# 6. FAILED PAYMENT ATTEMPTS
# =====================================================

def generate_failed_payments(conn):

    result = execute(conn, """
        INSERT INTO staypulse.payments (
            booking_id,
            payment_type_id,
            transaction_reference,
            transaction_type,
            transaction_status,
            amount,
            currency_code,
            transaction_at,
            remarks
        )

        SELECT
            b.booking_id,
            t.payment_type_id,

            'SP-V2-FAIL-' || b.booking_id,

            'Payment',
            'Failed',

            b.first_payment,
            b.currency_code,
            b.booking_created_at,

            'Synthetic payment authorization failure'

        FROM sp_financial_plan_v2 b

        CROSS JOIN staypulse.payment_types t

        WHERE t.payment_code = 'CREDIT_CARD'
        AND mod(b.booking_id, 23) = 0
        AND b.first_payment > 0
    """)

    print(
        f"Failed payment attempts generated: "
        f"{result.rowcount:,}"
    )


# =====================================================
# 7. REFUNDS
# =====================================================

def generate_refunds(conn):

    result = execute(conn, """
        INSERT INTO staypulse.payments (
            booking_id,
            payment_type_id,
            transaction_reference,
            transaction_type,
            transaction_status,
            parent_payment_id,
            amount,
            currency_code,
            transaction_at,
            remarks
        )

        SELECT
            p.booking_id,
            p.payment_type_id,

            'SP-V2-REFUND-' || p.booking_id,

            'Refund',
            'Successful',
            p.payment_id,

            CASE
                WHEN mod(p.booking_id, 3) = 0
                THEN p.amount
                ELSE ROUND(p.amount * 0.50, 2)
            END,

            p.currency_code,

            GREATEST(
                b.cancelled_at,
                p.transaction_at
            ),

            'Synthetic management-approved refund'

        FROM staypulse.payments p

        JOIN sp_financial_plan_v2 b
            USING (booking_id)

        WHERE b.status_code = 'CANCELLED'

        AND p.transaction_reference =
            'SP-V2-P1-' || p.booking_id

        AND p.transaction_status = 'Successful'
        AND mod(p.booking_id, 5) <> 0
        AND ROUND(p.amount * 0.50, 2) > 0
    """)

    print(
        f"Refund transactions generated: "
        f"{result.rowcount:,}"
    )


# =====================================================
# 8. CHARGEBACKS
# =====================================================

def generate_chargebacks(conn):

    result = execute(conn, """
        INSERT INTO staypulse.payments (
            booking_id,
            payment_type_id,
            transaction_reference,
            transaction_type,
            transaction_status,
            parent_payment_id,
            amount,
            currency_code,
            transaction_at,
            remarks
        )

        SELECT
            p.booking_id,
            p.payment_type_id,

            'SP-V2-CB-' || p.booking_id,

            'Chargeback',
            'Successful',
            p.payment_id,

            ROUND(p.amount * 0.20, 2),

            p.currency_code,

            b.actual_checkout_at
                + INTERVAL '1 day',

            'Synthetic card payment dispute'

        FROM staypulse.payments p

        JOIN sp_financial_plan_v2 b
            USING (booking_id)

        JOIN staypulse.payment_types t
            USING (payment_type_id)

        WHERE b.status_code = 'CHECKED_OUT'

        AND p.transaction_reference =
            'SP-V2-P1-' || p.booking_id

        AND t.payment_code = 'CREDIT_CARD'

        AND p.transaction_status = 'Successful'

        AND mod(p.booking_id, 97) = 0

        AND ROUND(p.amount * 0.20, 2) > 0

        AND b.actual_checkout_at
            + INTERVAL '1 day'
            < CAST(:end_date AS date)
            + INTERVAL '1 day'
    """)

    print(
        f"Chargebacks generated: "
        f"{result.rowcount:,}"
    )


# =====================================================
# 9. ANCILLARY SERVICE REVENUE
# =====================================================

def generate_ancillary_revenue(conn):

    result = execute(conn, """
        INSERT INTO staypulse.ancillary_revenue (
            physical_property_id,
            booking_id,
            revenue_category_id,
            service_date,
            service_description,
            quantity,
            unit_price,
            currency_code,
            revenue_status
        )

        SELECT
            b.physical_property_id,
            b.booking_id,
            r.revenue_category_id,
            b.checkin_date,

            'SP-V2: ' || service.category_code,

            1,

            ROUND(
                b.total_booking_value
                * service.revenue_fraction,
                2
            ),

            b.currency_code,
            'Recognized'

        FROM sp_financial_plan_v2 b

        CROSS JOIN LATERAL (

            VALUES
                (
                    'BREAKFAST',
                    0.06,
                    mod(b.booking_id, 3) = 0
                ),
                (
                    'LAUNDRY',
                    0.025,
                    mod(b.booking_id, 7) = 0
                ),
                (
                    'ROOM_SERVICE',
                    0.04,
                    mod(b.booking_id, 5) = 0
                )

        ) AS service(
            category_code,
            revenue_fraction,
            eligible
        )

        JOIN staypulse.revenue_categories r
            ON service.category_code = r.category_code

        WHERE b.status_code = 'CHECKED_OUT'
        AND service.eligible

        AND b.checkin_date BETWEEN
            :start_date AND :end_date
    """)

    print(
        f"Ancillary service records generated: "
        f"{result.rowcount:,}"
    )


# =====================================================
# 10. RETAINED CANCELLATION AND NO-SHOW FEES
# =====================================================

def generate_retained_charges(conn):

    result = execute(conn, """
        WITH retained AS (

            SELECT

                booking_id,

                SUM(
                    CASE
                        WHEN transaction_type = 'Payment'
                        THEN amount

                        WHEN transaction_type IN (
                            'Refund',
                            'Chargeback'
                        )
                        THEN -amount

                        ELSE 0
                    END
                ) AS retained_amount

            FROM staypulse.payments

            WHERE transaction_status = 'Successful'

            GROUP BY booking_id

        )

        INSERT INTO staypulse.ancillary_revenue (
            physical_property_id,
            booking_id,
            revenue_category_id,
            service_date,
            service_description,
            quantity,
            unit_price,
            currency_code,
            revenue_status
        )

        SELECT
            b.physical_property_id,
            b.booking_id,
            r.revenue_category_id,

            CASE
                WHEN b.status_code = 'CANCELLED'
                THEN b.cancelled_at::date
                ELSE b.checkin_date
            END,

            'SP-V2: retained booking charge',

            1,
            p.retained_amount,
            b.currency_code,
            'Recognized'

        FROM sp_financial_plan_v2 b

        JOIN retained p USING (booking_id)

        JOIN staypulse.revenue_categories r

            ON r.category_code = CASE

                WHEN b.status_code = 'CANCELLED'
                THEN 'CANCELLATION'

                ELSE 'NO_SHOW'

            END

        WHERE b.status_code IN (
            'CANCELLED',
            'NO_SHOW'
        )

        AND p.retained_amount > 0
    """)

    print(
        f"Retained booking charges generated: "
        f"{result.rowcount:,}"
    )


# =====================================================
# 11. EXTEND SYNTHETIC FX COVERAGE
# =====================================================

def extend_exchange_rates(conn):

    result = execute(conn, """
        WITH relevant_dates AS (

            SELECT booking_created_at::date AS d
            FROM staypulse.bookings

            UNION ALL

            SELECT checkout_date
            FROM staypulse.bookings

            UNION ALL

            SELECT transaction_at::date
            FROM staypulse.payments

            UNION ALL

            SELECT service_date
            FROM staypulse.ancillary_revenue

        ),

        bounds AS (

            SELECT
                LEAST(MIN(d), :start_date)
                    AS first_date,

                GREATEST(MAX(d), :end_date)
                    AS last_date

            FROM relevant_dates

        )

        INSERT INTO staypulse.exchange_rates (
            rate_date,
            currency_code,
            usd_conversion_rate,
            rate_source
        )

        SELECT
            d::date,
            f.currency_code,
            f.rate,
            'Synthetic'

        FROM bounds b

        CROSS JOIN LATERAL generate_series(
            b.first_date::timestamp,
            b.last_date::timestamp,
            INTERVAL '1 day'
        ) d

        CROSS JOIN (

            VALUES
                ('AED', 0.272294),
                ('SAR', 0.266667),
                ('BHD', 2.659574),
                ('MYR', 0.23),
                ('IDR', 0.000062),
                ('TRY', 0.025)

        ) f(currency_code, rate)

        ON CONFLICT (
            rate_date,
            currency_code
        )

        DO NOTHING
    """)

    print(
        f"Additional FX rates generated: "
        f"{result.rowcount:,}"
    )


# =====================================================
# 12. FINANCIAL DATA VALIDATION
# =====================================================

def validate_financial_data(conn):

    checks = {

        "Planned collection reconciliation": """

            SELECT COUNT(*)

            FROM sp_financial_plan_v2 b

            LEFT JOIN (

                SELECT
                    booking_id,

                    SUM(amount) AS collected

                FROM staypulse.payments

                WHERE transaction_type = 'Payment'

                AND transaction_status = 'Successful'

                GROUP BY booking_id

            ) p USING (booking_id)

            WHERE ABS(
                b.planned_collection
                - COALESCE(p.collected, 0)
            ) > 0.01
        """,

        "Invalid payment relationships": """

            SELECT COUNT(*)

            FROM staypulse.payments p

            LEFT JOIN staypulse.payments parent

                ON p.parent_payment_id =
                   parent.payment_id

            WHERE p.transaction_type IN (
                'Refund',
                'Chargeback'
            )

            AND (

                parent.payment_id IS NULL

                OR parent.booking_id <> p.booking_id

                OR parent.currency_code <> p.currency_code

                OR parent.transaction_type <> 'Payment'

                OR parent.transaction_status <> 'Successful'

                OR parent.transaction_at > p.transaction_at

            )
        """,

        "Excess refunds or chargebacks": """

            SELECT COUNT(*)

            FROM (

                SELECT
                    parent.payment_id,
                    parent.amount

                FROM staypulse.payments parent

                JOIN staypulse.payments child

                    ON child.parent_payment_id =
                       parent.payment_id

                WHERE child.transaction_status =
                    'Successful'

                GROUP BY
                    parent.payment_id,
                    parent.amount

                HAVING SUM(child.amount) >
                    parent.amount

            ) invalid
        """,

        "Payment currency mismatch": """

            SELECT COUNT(*)

            FROM staypulse.payments p

            JOIN staypulse.bookings b
                USING (booking_id)

            WHERE p.currency_code <> b.currency_code
        """,

        "Invalid payment timestamps": """

            SELECT COUNT(*)

            FROM staypulse.payments p

            JOIN staypulse.bookings b
                USING (booking_id)

            WHERE p.transaction_at <
                b.booking_created_at

            OR p.transaction_at >=
                CAST(:end_date AS date)
                + INTERVAL '1 day'
        """,

        "Negative net booking collections": """

            SELECT COUNT(*)

            FROM (

                SELECT booking_id

                FROM staypulse.payments

                WHERE transaction_status = 'Successful'

                GROUP BY booking_id

                HAVING SUM(

                    CASE
                        WHEN transaction_type = 'Payment'
                        THEN amount
                        ELSE -amount
                    END

                ) < 0

            ) invalid
        """,

        "Missing payment FX rates": """

            SELECT COUNT(*)

            FROM staypulse.payments p

            LEFT JOIN staypulse.exchange_rates fx

                ON fx.currency_code = p.currency_code

                AND fx.rate_date =
                    p.transaction_at::date

            WHERE fx.exchange_rate_id IS NULL
        """,

        "Missing ancillary FX rates": """

            SELECT COUNT(*)

            FROM staypulse.ancillary_revenue a

            LEFT JOIN staypulse.exchange_rates fx

                ON fx.currency_code = a.currency_code

                AND fx.rate_date = a.service_date

            WHERE fx.exchange_rate_id IS NULL
        """,

        "Missing room revenue FX rates": """

            SELECT COUNT(*)

            FROM staypulse.booking_room_nights n

            JOIN staypulse.booking_items i
                USING (booking_item_id)

            JOIN staypulse.bookings b
                USING (booking_id)

            LEFT JOIN staypulse.exchange_rates fx

                ON fx.currency_code = b.currency_code

                AND fx.rate_date = n.stay_date

            WHERE n.recognized_room_revenue <> 0

            AND fx.exchange_rate_id IS NULL
        """,

        "Ancillary property or currency mismatch": """

            SELECT COUNT(*)

            FROM staypulse.ancillary_revenue a

            JOIN staypulse.bookings b
                USING (booking_id)

            JOIN staypulse.properties p
                USING (property_id)

            WHERE a.physical_property_id <>
                p.physical_property_id

            OR a.currency_code <> b.currency_code
        """,

        "Negative ancillary revenue": """

            SELECT COUNT(*)

            FROM staypulse.ancillary_revenue

            WHERE net_revenue < 0
        """

    }

    print("\nFINANCIAL VALIDATION")

    for name, query in checks.items():

        errors = scalar(conn, query)

        if errors != 0:
            raise RuntimeError(
                f"{name}: FAILED ({errors})"
            )

        print(f"{name}: PASSED")

    print("\nALL FINANCIAL VALIDATIONS PASSED")


# =====================================================
# 13. FINANCIAL REPORTING
# =====================================================

def print_financial_summary(conn):

    show(conn, "PAYMENT DISTRIBUTION", """

        SELECT

            transaction_type,
            transaction_status,
            COUNT(*) AS transactions

        FROM staypulse.payments

        GROUP BY
            transaction_type,
            transaction_status

        ORDER BY
            transaction_type,
            transaction_status
    """)

    show(conn, "ANCILLARY REVENUE DISTRIBUTION", """

        SELECT

            r.category_name,
            COUNT(*) AS records,

            ROUND(
                SUM(
                    a.net_revenue
                    * fx.usd_conversion_rate
                ),
                2
            ) AS revenue_usd

        FROM staypulse.ancillary_revenue a

        JOIN staypulse.revenue_categories r
            USING (revenue_category_id)

        JOIN staypulse.exchange_rates fx

            ON fx.currency_code = a.currency_code

            AND fx.rate_date = a.service_date

        WHERE a.revenue_status = 'Recognized'

        AND a.service_date BETWEEN
            :start_date AND :end_date

        GROUP BY r.category_name

        ORDER BY revenue_usd DESC
    """)

    show(conn, "FINANCIAL KPI SUMMARY - USD", """

        WITH room_revenue AS (

            SELECT

                SUM(
                    n.recognized_room_revenue
                    * fx.usd_conversion_rate
                ) AS revenue

            FROM staypulse.booking_room_nights n

            JOIN staypulse.booking_items i
                USING (booking_item_id)

            JOIN staypulse.bookings b
                USING (booking_id)

            JOIN staypulse.exchange_rates fx

                ON fx.currency_code = b.currency_code

                AND fx.rate_date = n.stay_date

            WHERE n.stay_date BETWEEN
                :start_date AND :end_date

        ),

        ancillary AS (

            SELECT

                COALESCE(
                    SUM(
                        a.net_revenue
                        * fx.usd_conversion_rate
                    ),
                    0
                ) AS revenue

            FROM staypulse.ancillary_revenue a

            JOIN staypulse.exchange_rates fx

                ON fx.currency_code = a.currency_code

                AND fx.rate_date = a.service_date

            WHERE a.revenue_status = 'Recognized'

            AND a.service_date BETWEEN
                :start_date AND :end_date

        ),

        inventory AS (

            SELECT
                SUM(srn) AS sellable,
                SUM(urn) AS occupied

            FROM staypulse.physical_property_inventory_daily

            WHERE inventory_date BETWEEN
                :start_date AND :end_date

        )

        SELECT

            ROUND(r.revenue, 2)
                AS room_revenue_usd,

            ROUND(a.revenue, 2)
                AS ancillary_revenue_usd,

            ROUND(r.revenue + a.revenue, 2)
                AS total_revenue_usd,

            ROUND(
                r.revenue / NULLIF(i.occupied, 0),
                2
            ) AS adr_usd,

            ROUND(
                r.revenue / NULLIF(i.sellable, 0),
                2
            ) AS revpar_usd,

            ROUND(
                (r.revenue + a.revenue)
                / NULLIF(i.sellable, 0),
                2
            ) AS trevpar_usd

        FROM room_revenue r

        CROSS JOIN ancillary a

        CROSS JOIN inventory i
    """)

    show(conn, "PAYMENT COLLECTION SUMMARY - USD", """

        SELECT

            ROUND(
                COALESCE(SUM(
                    p.amount * fx.usd_conversion_rate
                ) FILTER (
                    WHERE p.transaction_type = 'Payment'
                ), 0), 2
            ) AS collections_usd,

            ROUND(
                COALESCE(SUM(
                    p.amount * fx.usd_conversion_rate
                ) FILTER (
                    WHERE p.transaction_type = 'Refund'
                ), 0), 2
            ) AS refunds_usd,

            ROUND(
                COALESCE(SUM(
                    p.amount * fx.usd_conversion_rate
                ) FILTER (
                    WHERE p.transaction_type = 'Chargeback'
                ), 0), 2
            ) AS chargebacks_usd,

            ROUND(
                SUM(

                    CASE

                        WHEN p.transaction_type = 'Payment'

                        THEN p.amount * fx.usd_conversion_rate

                        ELSE -p.amount * fx.usd_conversion_rate

                    END

                ), 2

            ) AS net_collections_usd

        FROM staypulse.payments p

        JOIN staypulse.exchange_rates fx

            ON fx.currency_code = p.currency_code

            AND fx.rate_date = p.transaction_at::date

        WHERE p.transaction_status = 'Successful'

        AND p.transaction_at::date BETWEEN
            :start_date AND :end_date
    """)


# =====================================================
# 14. MAIN EXECUTION
# =====================================================

def main():

    print("=" * 65)
    print("STAYPULSE V2 - FINANCIAL REBUILD")
    print("=" * 65)

    print("Environment: DEVELOPMENT")
    print("Database:", url.database)
    print("Host:", url.host)

    with engine.connect() as conn:

        print("\nPRE-EXECUTION VALIDATION")

        preflight(conn)

    confirmation = input(
        "\nType REBUILD-FINANCIALS-V2 to continue: "
    )

    if confirmation != "REBUILD-FINANCIALS-V2":

        print("Operation cancelled.")
        return

    with engine.begin() as conn:

        conn.execute(text(
            "SET LOCAL TIME ZONE 'UTC'"
        ))

        conn.execute(text("""
            LOCK TABLE
                staypulse.payments,
                staypulse.ancillary_revenue
            IN SHARE ROW EXCLUSIVE MODE
        """))

        preflight(conn)

        create_financial_plan(conn)

        generate_payments(conn)

        generate_failed_payments(conn)

        generate_refunds(conn)

        generate_chargebacks(conn)

        generate_ancillary_revenue(conn)

        generate_retained_charges(conn)

        extend_exchange_rates(conn)

        validate_financial_data(conn)

        print_financial_summary(conn)

        print("\nFINAL TABLE COUNTS")

        for table in [
            "payments",
            "ancillary_revenue",
            "exchange_rates"
        ]:

            count = scalar(conn, f"""
                SELECT COUNT(*)
                FROM staypulse.{table}
            """)

            print(f"{table}: {count:,}")

    print("\nTransaction committed successfully.")

    print("=" * 65)
    print("FINANCIAL REBUILD COMPLETED")
    print("=" * 65)


if __name__ == "__main__":

    try:
        main()

    finally:
        engine.dispose()
