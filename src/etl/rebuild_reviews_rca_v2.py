
"""
StayPulse V2 - Reviews, Ratings and RCA Rebuild.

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

    print(
        pd.read_sql(
            text(query),
            conn,
            params=PARAMS
        ).to_string(index=False)
    )


# =====================================================
# 2. PRE-EXECUTION VALIDATION
# =====================================================

def preflight(conn):

    bookings = scalar(conn, """
        SELECT COUNT(*)
        FROM staypulse.bookings
    """)

    if bookings != 71196:
        raise RuntimeError("Unexpected booking count.")

    for table in [
        "reviews",
        "review_issues",
        "review_rca"
    ]:

        count = scalar(conn, f"""
            SELECT COUNT(*)
            FROM staypulse.{table}
        """)

        if count != 0:
            raise RuntimeError(
                f"{table} is not empty. "
                "Operation stopped."
            )

    sources = scalar(conn, """
        SELECT COUNT(*)
        FROM staypulse.review_sources
        WHERE is_active
    """)

    if sources == 0:
        raise RuntimeError("No active review sources.")

    categories = scalar(conn, """
        SELECT COUNT(*)
        FROM staypulse.issue_categories
        WHERE is_active
    """)

    if categories == 0:
        raise RuntimeError("No active issue categories.")

    print("Booking data: PASSED")
    print("Review tables: PASSED")
    print("Reference data: PASSED")


# =====================================================
# 3. REVIEW GENERATION PLAN
# =====================================================

def create_review_plan(conn):

    execute(conn, """
        CREATE TEMP TABLE sp_review_plan_v2
        ON COMMIT DROP AS

        WITH eligible AS (

            SELECT

                b.booking_id,
                b.actual_checkout_at,

                ROW_NUMBER() OVER (
                    ORDER BY
                        md5(
                            b.booking_id::text
                            || '-review-v2-42'
                        ),
                        b.booking_id
                ) AS rn,

                COUNT(*) OVER () AS total

            FROM staypulse.bookings b

            JOIN staypulse.booking_statuses s
                USING (booking_status_id)

            WHERE s.status_code = 'CHECKED_OUT'

            AND b.actual_checkout_at IS NOT NULL

            AND b.actual_checkout_at <
                CAST(:end_date AS date)
                + INTERVAL '1 day'

        ),

        sources AS (

            SELECT

                review_source_id,
                max_rating,

                ROW_NUMBER() OVER (
                    ORDER BY review_source_id
                ) AS rn,

                COUNT(*) OVER () AS total

            FROM staypulse.review_sources

            WHERE is_active

        ),

        planned AS (

            SELECT

                e.booking_id,
                e.actual_checkout_at,

                s.review_source_id,
                s.max_rating,

                CASE

                    WHEN mod(e.rn, 20) < 13
                    THEN 8 + mod(e.rn, 3)

                    WHEN mod(e.rn, 20) < 17
                    THEN 6 + mod(e.rn, 2)

                    ELSE 2 + mod(e.rn, 3)

                END AS score,

                e.actual_checkout_at

                + CASE

                    WHEN mod(e.booking_id, 10) < 8

                    THEN (
                        2 + mod(e.rn, 71)
                    ) * INTERVAL '1 hour'

                    ELSE (
                        73 + mod(e.rn, 48)
                    ) * INTERVAL '1 hour'

                END AS review_at

            FROM eligible e

            JOIN sources s

                ON s.rn =
                    1 + mod(e.rn - 1, s.total)

            WHERE e.rn <= ROUND(e.total * 0.40)

        )

        SELECT

            *,

            CASE

                WHEN mod(booking_id, 4) <> 0

                AND review_at
                    + (
                        1 + mod(booking_id, 48)
                    ) * INTERVAL '1 hour'

                    < CAST(:end_date AS date)
                      + INTERVAL '1 day'

                THEN review_at
                    + (
                        1 + mod(booking_id, 48)
                    ) * INTERVAL '1 hour'

            END AS response_at

        FROM planned

        WHERE review_at <
            CAST(:end_date AS date)
            + INTERVAL '1 day'
    """)

    print(
        "Review plan created:",
        f"{scalar(conn, 'SELECT COUNT(*) FROM sp_review_plan_v2'):,}"
    )


# =====================================================
# 4. GENERATE REVIEWS
# =====================================================

def generate_reviews(conn):

    result = execute(conn, """
        INSERT INTO staypulse.reviews (

            booking_id,
            review_source_id,
            external_review_reference,
            original_rating,
            rating_scale,
            review_at,
            response_at,
            review_headline,
            positive_feedback,
            negative_feedback,
            review_language

        )

        SELECT

            p.booking_id,
            p.review_source_id,

            'SP-V2-REV-' || p.booking_id,

            ROUND(
                p.score * p.max_rating::numeric / 10,
                2
            ),

            p.max_rating,

            p.review_at,
            p.response_at,

            CASE

                WHEN p.score >= 8
                THEN CASE mod(p.booking_id, 3)

                    WHEN 0 THEN 'Excellent hospitality'
                    WHEN 1 THEN 'Comfortable stay'
                    ELSE 'Great hotel experience'

                END

                WHEN p.score >= 5
                THEN 'Average stay'

                ELSE 'Stay needs improvement'

            END,

            CASE

                WHEN p.score >= 8
                THEN CASE mod(p.booking_id, 3)

                    WHEN 0
                    THEN 'Friendly staff and clean room.'

                    WHEN 1
                    THEN 'Good location and comfortable bed.'

                    ELSE 'Smooth check-in and helpful reception.'

                END

                WHEN p.score >= 5

                THEN 'Convenient location.'

            END,

            CASE

                WHEN p.score < 5

                THEN 'Room and service experience needs improvement.'

                WHEN p.score < 8

                THEN 'Some services could be improved.'

            END,

            'en'

        FROM sp_review_plan_v2 p
    """)

    print(f"Reviews generated: {result.rowcount:,}")


# =====================================================
# 5. GENERATE REVIEW ISSUES
# =====================================================

def generate_review_issues(conn):

    result = execute(conn, """
        INSERT INTO staypulse.review_issues (

            review_id,
            issue_category_id,
            issue_description,
            severity,
            controllability,
            responsible_department,
            extraction_method,
            created_at

        )

        SELECT

            r.review_id,
            c.issue_category_id,

            'Synthetic guest complaint: '
                || c.l2_category,

            CASE

                WHEN c.l2_category IN (

                    'AC Not Working',
                    'Hot Water Unavailable',
                    'Room Cleanliness',
                    'Rude Staff'

                )

                THEN 'High'

                WHEN c.l2_category IN (

                    'Towels Missing',
                    'Toiletries Missing'

                )

                THEN 'Low'

                ELSE 'Medium'

            END,

            'Controllable',

            c.default_department,

            'Synthetic',

            r.review_at

        FROM staypulse.reviews r

        CROSS JOIN LATERAL (

            SELECT i.*

            FROM staypulse.issue_categories i

            WHERE i.is_active

            AND i.l2_category IN (

                'Check-in Delay',
                'Unresponsive Staff',
                'Toiletries Missing',
                'Towels Missing',
                'Wi-Fi Unavailable',
                'Delayed Housekeeping',
                'Delayed Room Service',
                'Room Cleanliness',
                'Unpleasant Smell',
                'Old Furniture',
                'AC Not Working',
                'Plumbing Issue',
                'Breakfast Quality',
                'Hot Water Unavailable',
                'Rude Staff'

            )

            ORDER BY md5(
                r.booking_id::text
                || ':'
                || i.issue_category_id::text
            )

            LIMIT (
                1 + mod(r.booking_id, 2)
            )

        ) c

        WHERE r.rating_category = 'Unhappy'
    """)

    print(
        f"Review issues generated: "
        f"{result.rowcount:,}"
    )

    # Make synthetic negative feedback consistent
    # with the generated complaint categories.

    execute(conn, """
        UPDATE staypulse.reviews r

        SET negative_feedback = x.feedback

        FROM (

            SELECT

                ri.review_id,

                STRING_AGG(

                    ic.l2_category,

                    '; '

                    ORDER BY ic.issue_category_id

                ) AS feedback

            FROM staypulse.review_issues ri

            JOIN staypulse.issue_categories ic
                USING (issue_category_id)

            GROUP BY ri.review_id

        ) x

        WHERE r.review_id = x.review_id
    """)

    print("Review feedback synchronized with issues.")


# =====================================================
# 6. GENERATE ROOT CAUSE ANALYSIS
# =====================================================

def generate_rca(conn):

    result = execute(conn, """
        WITH rca_plan AS (

            SELECT

                i.review_issue_id,
                i.responsible_department,

                c.l2_category,

                r.review_at AS created_at,

                r.review_at
                    + INTERVAL '6 hours'
                    AS submitted_at,

                r.review_at

                    + (
                        12 + mod(i.review_issue_id, 85)
                    ) * INTERVAL '1 hour'

                    AS proposed_closed_at,

                (
                    r.review_at
                    + INTERVAL '72 hours'
                )::date AS target_date

            FROM staypulse.review_issues i

            JOIN staypulse.reviews r
                USING (review_id)

            JOIN staypulse.issue_categories c
                USING (issue_category_id)

        ),

        final_plan AS (

            SELECT

                *,

                CASE

                    WHEN mod(review_issue_id, 5) <> 0

                    AND proposed_closed_at <
                        CAST(:end_date AS date)
                        + INTERVAL '1 day'

                    THEN TRUE

                    ELSE FALSE

                END AS should_close

            FROM rca_plan

        )

        INSERT INTO staypulse.review_rca (

            review_issue_id,
            internal_fact_check,
            root_cause,

            why_1,
            why_2,
            why_3,
            why_4,
            why_5,

            corrective_action,
            preventive_action,
            guest_recovery_action,

            action_owner,
            target_date,
            rca_status,

            created_at,
            submitted_at,
            closed_at,
            updated_at

        )

        SELECT

            review_issue_id,

            'Synthetic operational fact check: '
                || l2_category,

            CASE

                WHEN responsible_department =
                    'Housekeeping'

                THEN 'Room readiness checklist was not verified.'

                WHEN responsible_department =
                    'Engineering'

                THEN 'Preventive maintenance checks were missed.'

                ELSE

                    'Service delivery standards were not followed.'

            END,

            'Guest experienced: ' || l2_category,

            'Service delivery did not meet expectations.',

            'Required operational check was missed.',

            'Supervisor verification was insufficient.',

            'Process monitoring and accountability need improvement.',

            'Investigate and resolve: '
                || l2_category,

            'Introduce supervisor verification and monitor recurring issues.',

            'Contact guest, acknowledge concern and offer appropriate recovery.',

            responsible_department || ' Lead',

            target_date,

            CASE

                WHEN should_close THEN 'Closed'

                ELSE 'Pending'

            END,

            created_at,

            CASE

                WHEN should_close THEN submitted_at

            END,

            CASE

                WHEN should_close THEN proposed_closed_at

            END,

            CASE

                WHEN should_close THEN proposed_closed_at

                ELSE created_at

            END

        FROM final_plan
    """)

    print(f"RCA records generated: {result.rowcount:,}")


# =====================================================
# 7. DATA QUALITY VALIDATION
# =====================================================

def validate_reviews_rca(conn):

    checks = {

        "Review plan reconciliation": """

            SELECT ABS(

                (SELECT COUNT(*)
                 FROM sp_review_plan_v2)

                -

                (SELECT COUNT(*)
                 FROM staypulse.reviews)

            )
        """,

        "Duplicate reviewed bookings": """

            SELECT COUNT(*)

            FROM (

                SELECT booking_id

                FROM staypulse.reviews

                GROUP BY booking_id

                HAVING COUNT(*) > 1

            ) duplicates
        """,

        "Invalid review booking status": """

            SELECT COUNT(*)

            FROM staypulse.reviews r

            JOIN staypulse.bookings b
                USING (booking_id)

            JOIN staypulse.booking_statuses s
                USING (booking_status_id)

            WHERE s.status_code <> 'CHECKED_OUT'

            OR b.actual_checkout_at IS NULL
        """,

        "Review before checkout": """

            SELECT COUNT(*)

            FROM staypulse.reviews r

            JOIN staypulse.bookings b
                USING (booking_id)

            WHERE r.review_at <
                b.actual_checkout_at
        """,

        "Review after reporting cutoff": """

            SELECT COUNT(*)

            FROM staypulse.reviews

            WHERE review_at >=
                CAST(:end_date AS date)
                + INTERVAL '1 day'
        """,

        "Invalid review response timestamp": """

            SELECT COUNT(*)

            FROM staypulse.reviews

            WHERE response_at IS NOT NULL

            AND (

                response_at < review_at

                OR response_at >=
                    CAST(:end_date AS date)
                    + INTERVAL '1 day'

            )
        """,

        "Unhappy reviews without issues": """

            SELECT COUNT(*)

            FROM staypulse.reviews r

            WHERE r.rating_category = 'Unhappy'

            AND NOT EXISTS (

                SELECT 1

                FROM staypulse.review_issues i

                WHERE i.review_id = r.review_id

            )
        """,

        "Issues linked to non-unhappy reviews": """

            SELECT COUNT(*)

            FROM staypulse.review_issues i

            JOIN staypulse.reviews r
                USING (review_id)

            WHERE r.rating_category <> 'Unhappy'
        """,

        "Issues without RCA": """

            SELECT COUNT(*)

            FROM staypulse.review_issues i

            WHERE NOT EXISTS (

                SELECT 1

                FROM staypulse.review_rca r

                WHERE r.review_issue_id =
                    i.review_issue_id

            )
        """,

        "Invalid RCA closure": """

            SELECT COUNT(*)

            FROM staypulse.review_rca

            WHERE (

                rca_status = 'Closed'

                AND closed_at IS NULL

            )

            OR (

                rca_status <> 'Closed'

                AND closed_at IS NOT NULL

            )

            OR closed_at < created_at

            OR closed_at >=
                CAST(:end_date AS date)
                + INTERVAL '1 day'
        """

    }

    print("\nREVIEWS & RCA DATA VALIDATION")

    for name, query in checks.items():

        errors = scalar(conn, query)

        if errors:

            raise RuntimeError(
                f"{name}: FAILED ({errors})"
            )

        print(f"{name}: PASSED")

    print("\nALL REVIEWS & RCA VALIDATIONS PASSED")


# =====================================================
# 8. KPI REPORTING
# =====================================================

def print_summary(conn):

    show(conn, "REVIEW KPI SUMMARY", """

        WITH checkouts AS (

            SELECT COUNT(*) AS total

            FROM staypulse.bookings b

            JOIN staypulse.booking_statuses s
                USING (booking_status_id)

            WHERE s.status_code = 'CHECKED_OUT'

            AND b.actual_checkout_at <
                CAST(:end_date AS date)
                + INTERVAL '1 day'

        ),

        review_metrics AS (

            SELECT

                COUNT(*) AS total_reviews,

                COUNT(*) FILTER (

                    WHERE r.review_at <=
                        b.actual_checkout_at
                        + INTERVAL '72 hours'

                ) AS within_72_hours,

                COUNT(*) FILTER (

                    WHERE r.response_at IS NOT NULL

                ) AS responded_reviews,

                AVG(r.normalized_rating)
                    AS average_rating,

                AVG(

                    EXTRACT(
                        EPOCH FROM (

                            r.response_at
                            - r.review_at

                        )
                    ) / 3600

                ) AS average_response_hours

            FROM staypulse.reviews r

            JOIN staypulse.bookings b
                USING (booking_id)

        )

        SELECT

            c.total AS total_checkouts,

            r.total_reviews,

            r.within_72_hours,

            ROUND(

                100.0 * r.total_reviews
                / NULLIF(c.total, 0),

                2

            ) AS overall_conversion_pct,

            ROUND(

                100.0 * r.within_72_hours
                / NULLIF(c.total, 0),

                2

            ) AS conversion_72h_pct,

            ROUND(

                100.0 * r.within_72_hours
                / NULLIF(r.total_reviews, 0),

                2

            ) AS timeliness_pct,

            ROUND(
                r.average_rating, 2
            ) AS average_rating,

            ROUND(

                100.0 * r.responded_reviews
                / NULLIF(r.total_reviews, 0),

                2

            ) AS response_rate_pct,

            ROUND(
                r.average_response_hours::numeric,
                2
            ) AS avg_response_hours

        FROM checkouts c

        CROSS JOIN review_metrics r
    """)

    show(conn, "RATING DISTRIBUTION", """

        SELECT

            rating_category,

            COUNT(*) AS reviews,

            ROUND(
                AVG(normalized_rating),
                2
            ) AS average_rating

        FROM staypulse.reviews

        GROUP BY rating_category

        ORDER BY reviews DESC
    """)

    show(conn, "RCA PERFORMANCE", """

        SELECT

            COUNT(*) AS total_cases,

            COUNT(*) FILTER (
                WHERE rca_status = 'Closed'
            ) AS closed_cases,

            COUNT(*) FILTER (
                WHERE closed_at IS NULL
            ) AS open_cases,

            COUNT(*) FILTER (

                WHERE closed_at IS NULL

                AND target_date <= :end_date

            ) AS overdue_cases,

            ROUND(

                100.0 * COUNT(*) FILTER (
                    WHERE rca_status = 'Closed'
                )

                / NULLIF(COUNT(*), 0),

                2

            ) AS closure_rate_pct

        FROM staypulse.review_rca
    """)

    show(conn, "TOP 10 REVIEW ISSUES", """

        SELECT

            c.l2_category,

            COUNT(*) AS issue_count,

            SUM(i.severity_weight)
                AS weighted_severity_score

        FROM staypulse.review_issues i

        JOIN staypulse.issue_categories c
            USING (issue_category_id)

        GROUP BY c.l2_category

        ORDER BY
            weighted_severity_score DESC,
            issue_count DESC

        LIMIT 10
    """)

    show(conn, "WEEKLY TOP 3 ISSUE RECORDS", """

        SELECT COUNT(*) AS total_records

        FROM staypulse.vw_weekly_top_issues
    """)


# =====================================================
# 9. MAIN EXECUTION
# =====================================================

def main():

    print("=" * 65)
    print("STAYPULSE V2 - REVIEWS & RCA REBUILD")
    print("=" * 65)

    print("Environment: DEVELOPMENT")
    print("Database:", url.database)
    print("Host:", url.host)

    with engine.connect() as conn:

        preflight(conn)

    confirmation = input(

        "\nType REBUILD-REVIEWS-V2 to continue: "

    )

    if confirmation != "REBUILD-REVIEWS-V2":

        print("Operation cancelled.")
        return

    with engine.begin() as conn:

        conn.execute(text(
            "SET LOCAL TIME ZONE 'UTC'"
        ))

        conn.execute(text("""
            LOCK TABLE

                staypulse.reviews,
                staypulse.review_issues,
                staypulse.review_rca

            IN SHARE ROW EXCLUSIVE MODE
        """))

        preflight(conn)

        create_review_plan(conn)

        generate_reviews(conn)

        generate_review_issues(conn)

        generate_rca(conn)

        validate_reviews_rca(conn)

        print_summary(conn)

        print("\nFINAL TABLE COUNTS")

        for table in [

            "reviews",
            "review_issues",
            "review_rca"

        ]:

            count = scalar(conn, f"""

                SELECT COUNT(*)

                FROM staypulse.{table}

            """)

            print(f"{table}: {count:,}")

    print("\nTransaction committed successfully.")

    print("=" * 65)
    print("REVIEWS & RCA REBUILD COMPLETED")
    print("=" * 65)


if __name__ == "__main__":

    try:

        main()

    finally:

        engine.dispose()
