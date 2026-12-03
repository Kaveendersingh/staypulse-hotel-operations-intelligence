-- =====================================================
-- Project: StayPulse
-- Module: Business KPI Analysis
-- Database: PostgreSQL
-- =====================================================


-- Q01: Overall Inventory and Occupancy

SELECT
    SUM(crn) AS total_crn,
    SUM(srn) AS total_srn,
    SUM(brn) AS total_brn,
    SUM(urn) AS total_urn,
    SUM(blocked_rooms) AS blocked_room_nights,
    SUM(overbooked_rooms) AS overbooked_room_nights,

    ROUND(
        100.0 * SUM(urn) / NULLIF(SUM(srn), 0),
        2
    ) AS actual_occupancy_pct,

    ROUND(
        100.0 * SUM(brn) / NULLIF(SUM(srn), 0),
        2
    ) AS booked_occupancy_pct

FROM staypulse.vw_daily_occupancy;


-- Q02: Monthly Occupancy Trend and MoM Change

WITH monthly AS (
    SELECT
        DATE_TRUNC('month', inventory_date)::date
            AS report_month,

        SUM(srn) AS sellable_room_nights,
        SUM(urn) AS used_room_nights,

        ROUND(
            100.0 * SUM(urn) / NULLIF(SUM(srn), 0),
            2
        ) AS occupancy_pct

    FROM staypulse.vw_daily_occupancy
    GROUP BY 1
)

SELECT
    *,
    LAG(occupancy_pct) OVER (
        ORDER BY report_month
    ) AS previous_month_occupancy,

    occupancy_pct - LAG(occupancy_pct) OVER (
        ORDER BY report_month
    ) AS mom_change_pp

FROM monthly
ORDER BY report_month;


-- Q03: Booking Channel Performance

SELECT
    source_name,
    source_category,

    COUNT(*) AS total_bookings,

    COUNT(*) FILTER (
        WHERE LOWER(status_name) = 'cancelled'
    ) AS cancelled_bookings,

    COUNT(*) FILTER (
        WHERE LOWER(status_name) = 'no show'
    ) AS no_show_bookings,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE LOWER(status_name) = 'cancelled'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS cancellation_rate_pct,

    SUM(used_room_nights) AS used_room_nights,

    ROUND(AVG(length_of_stay), 2)
        AS avg_length_of_stay

FROM staypulse.vw_booking_summary

GROUP BY source_name, source_category
ORDER BY total_bookings DESC;


-- Q04: Property Occupancy Ranking

WITH property_performance AS (
    SELECT
        physical_property_id,
        SUM(srn) AS total_srn,
        SUM(urn) AS total_urn,

        ROUND(
            100.0 * SUM(urn) / NULLIF(SUM(srn), 0),
            2
        ) AS occupancy_pct

    FROM staypulse.vw_daily_occupancy
    GROUP BY physical_property_id
)

SELECT
    *,
    DENSE_RANK() OVER (
        ORDER BY occupancy_pct DESC NULLS LAST
    ) AS occupancy_rank

FROM property_performance
ORDER BY occupancy_rank;


-- Q05: Financial Collections by Currency

SELECT
    currency_code,
    SUM(total_transactions) AS transactions,
    SUM(successful_payments) AS gross_collections,
    SUM(successful_refunds) AS refunds,
    SUM(successful_chargebacks) AS chargebacks,
    SUM(net_collections) AS net_collections,

    ROUND(
        100.0 * SUM(successful_refunds) /
        NULLIF(SUM(successful_payments), 0),
        2
    ) AS refund_rate_pct

FROM staypulse.vw_payment_summary

GROUP BY currency_code
ORDER BY currency_code;


-- Q06: Overall Guest Rating

SELECT
    COUNT(*) AS total_reviews,

    ROUND(AVG(normalized_rating), 2)
        AS overall_rating,

    COUNT(*) FILTER (
        WHERE rating_category = 'Positive'
    ) AS positive_reviews,

    COUNT(*) FILTER (
        WHERE rating_category = 'Neutral'
    ) AS neutral_reviews,

    COUNT(*) FILTER (
        WHERE rating_category = 'Unhappy'
    ) AS unhappy_reviews,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE rating_category = 'Unhappy'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS unhappy_review_pct

FROM staypulse.vw_review_summary;


-- Q07: Review Conversion

WITH checkout_cohort AS (
    SELECT booking_id
    FROM staypulse.vw_booking_summary
    WHERE LOWER(status_name) = 'checked out'
),

reviewed_bookings AS (
    SELECT DISTINCT booking_id
    FROM staypulse.vw_review_summary
)

SELECT
    COUNT(*) AS total_checkouts,
    COUNT(r.booking_id) AS reviewed_bookings,

    ROUND(
        100.0 * COUNT(r.booking_id) /
        NULLIF(COUNT(*), 0),
        2
    ) AS review_conversion_pct

FROM checkout_cohort c

LEFT JOIN reviewed_bookings r
    ON c.booking_id = r.booking_id;


-- Q08: Weekly Top 3 Guest Issues

SELECT *
FROM staypulse.vw_weekly_top_issues
ORDER BY
    week_start DESC,
    physical_property_id,
    issue_rank;


-- Q09: Digital Check-in Adoption Funnel

SELECT
    SUM(total_checkin_events) AS total_checkins,
    SUM(eligible_events) AS eligible_checkins,
    SUM(excluded_events) AS excluded_checkins,
    SUM(links_sent) AS links_sent,
    SUM(forms_started) AS forms_started,
    SUM(identity_verified) AS identity_verified,
    SUM(payment_verified) AS payment_verified,
    SUM(completed_precheckins) AS completed_precheckins,
    SUM(access_codes_shared) AS access_codes_shared,

    ROUND(
        100.0 * SUM(completed_precheckins) /
        NULLIF(SUM(eligible_events), 0),
        2
    ) AS digital_adoption_pct

FROM staypulse.vw_digital_adoption;


-- Q10: Smart Lock Health by Physical Property

SELECT
    physical_property_id,

    COUNT(*) AS total_locks,

    COUNT(*) FILTER (
        WHERE operational_status = 'Live'
    ) AS live_locks,

    COUNT(*) FILTER (
        WHERE operational_status = 'Live'
        AND battery_level <= 20
    ) AS low_battery_locks,

    COUNT(*) FILTER (
        WHERE operational_status = 'Live'
        AND battery_level <= 10
    ) AS critical_battery_locks,

    COUNT(DISTINCT bridge_code) FILTER (
        WHERE bridge_status = 'Offline'
    ) AS offline_bridges,

    COUNT(*) FILTER (
        WHERE requires_attention
    ) AS locks_requiring_attention

FROM staypulse.vw_smart_lock_health

GROUP BY physical_property_id
ORDER BY locks_requiring_attention DESC;