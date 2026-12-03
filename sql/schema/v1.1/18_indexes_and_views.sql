-- =====================================================
-- Project: StayPulse
-- Database Version: 1.1
-- Module 18: Analytical SQL Views
-- Scope: Resume-ready MVP
-- =====================================================

BEGIN;

-- =====================================================
-- VIEW 01: Daily Occupancy
-- =====================================================

CREATE OR REPLACE VIEW staypulse.vw_daily_occupancy AS

SELECT
    physical_property_id,
    inventory_date,
    crn,
    blocked_rooms,
    srn,
    brn,
    urn,
    available_rooms,
    overbooked_rooms,

    ROUND(
        brn * 100.0 / NULLIF(srn, 0), 2
    ) AS booked_occupancy_pct,

    ROUND(
        urn * 100.0 / NULLIF(srn, 0), 2
    ) AS actual_occupancy_pct,

    ROUND(
        blocked_rooms * 100.0 / NULLIF(crn, 0), 2
    ) AS blocked_rooms_pct,

    CASE
        WHEN brn > srn THEN TRUE
        ELSE FALSE
    END AS is_overbooked

FROM staypulse.physical_property_inventory_daily;


-- =====================================================
-- VIEW 02: Booking Summary
-- =====================================================

CREATE OR REPLACE VIEW staypulse.vw_booking_summary AS

WITH item_summary AS (

    SELECT
        booking_id,
        COUNT(*) AS booked_rooms
    FROM staypulse.booking_items
    GROUP BY booking_id

),

night_summary AS (

    SELECT
        bi.booking_id,

        COUNT(*) FILTER (
            WHERE rn.is_booked
        ) AS booked_room_nights,

        COUNT(*) FILTER (
            WHERE rn.is_occupied
        ) AS used_room_nights,

        SUM(
            rn.recognized_room_revenue
        ) AS recognized_room_revenue

    FROM staypulse.booking_items bi

    JOIN staypulse.booking_room_nights rn
        ON bi.booking_item_id = rn.booking_item_id

    GROUP BY bi.booking_id

)

SELECT
    b.booking_id,
    b.invoice_number,
    b.property_id,
    b.guest_id,
    bs.source_name,
    bs.source_category,
    st.status_name,
    b.booking_created_at,
    b.checkin_date,
    b.checkout_date,
    b.length_of_stay,
    b.adults,
    b.children,
    b.currency_code,
    b.total_booking_value,
    b.commission_rate,

    COALESCE(i.booked_rooms, 0)
        AS booked_rooms,

    COALESCE(n.booked_room_nights, 0)
        AS booked_room_nights,

    COALESCE(n.used_room_nights, 0)
        AS used_room_nights,

    COALESCE(n.recognized_room_revenue, 0)
        AS recognized_room_revenue

FROM staypulse.bookings b

JOIN staypulse.booking_sources bs
    ON b.booking_source_id = bs.booking_source_id

JOIN staypulse.booking_statuses st
    ON b.booking_status_id = st.booking_status_id

LEFT JOIN item_summary i
    ON b.booking_id = i.booking_id

LEFT JOIN night_summary n
    ON b.booking_id = n.booking_id;


-- =====================================================
-- VIEW 03: Daily Room Revenue
-- =====================================================

CREATE OR REPLACE VIEW staypulse.vw_daily_room_revenue AS

WITH daily_revenue AS (

    SELECT
        prt.physical_property_id,
        rn.stay_date,
        b.currency_code,

        SUM(
            rn.recognized_room_revenue
        ) AS room_revenue

    FROM staypulse.booking_room_nights rn

    JOIN staypulse.booking_items bi
        ON rn.booking_item_id = bi.booking_item_id

    JOIN staypulse.property_room_types prt
        ON bi.property_room_type_id =
           prt.property_room_type_id

    JOIN staypulse.bookings b
        ON bi.booking_id = b.booking_id

    GROUP BY
        prt.physical_property_id,
        rn.stay_date,
        b.currency_code

)

SELECT
    i.physical_property_id,
    i.inventory_date,
    r.currency_code,
    i.srn,
    i.urn,

    COALESCE(r.room_revenue, 0)
        AS room_revenue,

    ROUND(
        COALESCE(r.room_revenue, 0)
        / NULLIF(i.urn, 0), 2
    ) AS adr,

    ROUND(
        COALESCE(r.room_revenue, 0)
        / NULLIF(i.srn, 0), 2
    ) AS revpar

FROM staypulse.physical_property_inventory_daily i

LEFT JOIN daily_revenue r
    ON i.physical_property_id = r.physical_property_id
    AND i.inventory_date = r.stay_date;


-- =====================================================
-- VIEW 04: Payment Summary
-- =====================================================

CREATE OR REPLACE VIEW staypulse.vw_payment_summary AS

SELECT
    booking_id,
    currency_code,

    COUNT(*) AS total_transactions,

    COALESCE(
        SUM(amount) FILTER (
            WHERE transaction_type = 'Payment'
            AND transaction_status = 'Successful'
        ), 0
    ) AS successful_payments,

    COALESCE(
        SUM(amount) FILTER (
            WHERE transaction_type = 'Refund'
            AND transaction_status = 'Successful'
        ), 0
    ) AS successful_refunds,

    COALESCE(
        SUM(amount) FILTER (
            WHERE transaction_type = 'Chargeback'
            AND transaction_status = 'Successful'
        ), 0
    ) AS successful_chargebacks,

    SUM(
        CASE
            WHEN transaction_status <> 'Successful'
                THEN 0
            WHEN transaction_type = 'Payment'
                THEN amount
            WHEN transaction_type IN (
                'Refund', 'Chargeback'
            )
                THEN -amount
            ELSE 0
        END
    ) AS net_collections

FROM staypulse.payments

GROUP BY
    booking_id,
    currency_code;


-- =====================================================
-- VIEW 05: Review Summary
-- =====================================================

CREATE OR REPLACE VIEW staypulse.vw_review_summary AS

SELECT
    r.review_id,
    r.booking_id,
    b.property_id,
    rs.source_name AS review_source,
    r.original_rating,
    r.rating_scale,
    r.normalized_rating,
    r.rating_category,
    r.review_headline,
    r.positive_feedback,
    r.negative_feedback,
    r.review_at,
    r.response_at,

    ROUND(
        EXTRACT(
            EPOCH FROM (
                r.response_at - r.review_at
            )
        ) / 3600, 2
    ) AS response_hours

FROM staypulse.reviews r

JOIN staypulse.bookings b
    ON r.booking_id = b.booking_id

JOIN staypulse.review_sources rs
    ON r.review_source_id = rs.review_source_id;


-- =====================================================
-- VIEW 06: Weekly Top 3 Issues
-- =====================================================

CREATE OR REPLACE VIEW staypulse.vw_weekly_top_issues AS

WITH weekly_issues AS (

    SELECT
        p.physical_property_id,

        DATE_TRUNC(
            'week',
            r.review_at AT TIME ZONE 'UTC'
        )::DATE AS week_start,

        ic.l1_category,
        ic.l2_category,

        COUNT(*) AS issue_count,

        SUM(ri.severity_weight)
            AS weighted_severity_score,

        MAX(ri.severity_weight)
            AS maximum_severity

    FROM staypulse.review_issues ri

    JOIN staypulse.reviews r
        ON ri.review_id = r.review_id

    JOIN staypulse.bookings b
        ON r.booking_id = b.booking_id

    JOIN staypulse.properties p
        ON b.property_id = p.property_id

    JOIN staypulse.issue_categories ic
        ON ri.issue_category_id = ic.issue_category_id

    WHERE r.rating_category = 'Unhappy'

    GROUP BY
        p.physical_property_id,
        DATE_TRUNC(
            'week',
            r.review_at AT TIME ZONE 'UTC'
        )::DATE,
        ic.l1_category,
        ic.l2_category

),

ranked_issues AS (

    SELECT
        *,

        ROW_NUMBER() OVER (

            PARTITION BY
                physical_property_id,
                week_start

            ORDER BY
                weighted_severity_score DESC,
                maximum_severity DESC,
                issue_count DESC,
                l1_category,
                l2_category

        ) AS issue_rank

    FROM weekly_issues

)

SELECT *
FROM ranked_issues
WHERE issue_rank <= 3;


-- =====================================================
-- VIEW 07: Digital Adoption
-- =====================================================

CREATE OR REPLACE VIEW staypulse.vw_digital_adoption AS

SELECT
    b.property_id,

    (
        ce.scheduled_checkin_at AT TIME ZONE 'UTC'
    )::DATE AS checkin_date,

    COUNT(*) AS total_checkin_events,

    COUNT(*) FILTER (
        WHERE ce.is_eligible
    ) AS eligible_events,

    COUNT(*) FILTER (
        WHERE NOT ce.is_eligible
    ) AS excluded_events,

    COUNT(*) FILTER (
        WHERE ce.is_eligible
        AND ce.link_sent_at IS NOT NULL
    ) AS links_sent,

    COUNT(*) FILTER (
        WHERE ce.is_eligible
        AND ce.form_started_at IS NOT NULL
    ) AS forms_started,

    COUNT(*) FILTER (
        WHERE ce.is_eligible
        AND ce.identity_verified_at IS NOT NULL
    ) AS identity_verified,

    COUNT(*) FILTER (
        WHERE ce.is_eligible
        AND ce.payment_verified_at IS NOT NULL
    ) AS payment_verified,

    COUNT(*) FILTER (
        WHERE ce.is_eligible
        AND ce.precheckin_completed_at IS NOT NULL
    ) AS completed_precheckins,

    COUNT(*) FILTER (
        WHERE ce.is_eligible
        AND ce.access_code_shared_at IS NOT NULL
    ) AS access_codes_shared,

    ROUND(

        COUNT(*) FILTER (
            WHERE ce.is_eligible
            AND ce.precheckin_completed_at IS NOT NULL
        ) * 100.0

        / NULLIF(
            COUNT(*) FILTER (
                WHERE ce.is_eligible
            ), 0
        ), 2

    ) AS digital_adoption_pct

FROM staypulse.checkin_events ce

JOIN staypulse.bookings b
    ON ce.booking_id = b.booking_id

GROUP BY
    b.property_id,
    (
        ce.scheduled_checkin_at AT TIME ZONE 'UTC'
    )::DATE;


-- =====================================================
-- VIEW 08: Smart Lock Health
-- =====================================================

CREATE OR REPLACE VIEW staypulse.vw_smart_lock_health AS

SELECT
    lock_id,
    physical_property_id,
    lock_code,
    room_number,
    manufacturer,
    model_name,
    bridge_code,
    battery_level,
    bridge_status,
    operational_status,
    installation_date,
    go_live_date,
    last_telemetry_at,

    CASE
        WHEN battery_level IS NULL THEN 'Unknown'
        WHEN battery_level <= 10 THEN 'Critical'
        WHEN battery_level <= 20 THEN 'Low Battery'
        WHEN battery_level <= 30 THEN 'Warning'
        ELSE 'Normal'
    END AS battery_health,

    CASE
        WHEN battery_level IS NULL THEN NULL
        WHEN battery_level <= 10 THEN 60
        WHEN battery_level <= 20 THEN 240
        WHEN battery_level <= 30 THEN 2880
        ELSE NULL
    END AS battery_maintenance_sla_minutes,

    CASE
        WHEN operational_status = 'Live'
        AND (
            battery_level <= 20
            OR bridge_status = 'Offline'
        )
        THEN TRUE
        ELSE FALSE
    END AS requires_attention

FROM staypulse.smart_locks;


-- =====================================================
-- VIEW 09: Guest Communication SLA
-- =====================================================

CREATE OR REPLACE VIEW staypulse.vw_communication_sla AS

SELECT
    gc.conversation_id,
    gc.booking_id,
    b.property_id,
    cc.channel_name,
    gc.query_category,
    gc.handling_type,
    gc.handover_required,
    gc.opened_at,
    gc.first_response_at,
    gc.closed_at,
    gc.first_response_minutes,
    gc.actual_closure_minutes,
    gc.adjusted_closure_minutes,
    gc.sla_paused_minutes,
    gc.closure_sla_minutes,
    gc.conversation_status,
    gc.guest_satisfaction_score,
    gc.reopen_count,

    CASE
        WHEN gc.conversation_status <> 'Closed'
            THEN 'Open'
        WHEN gc.adjusted_closure_minutes
            <= gc.closure_sla_minutes
            THEN 'Within SLA'
        ELSE 'Breached'
    END AS closure_sla_status,

    CASE
        WHEN gc.conversation_status <> 'Closed'
            THEN 'Open'
        WHEN gc.adjusted_closure_minutes <= 60
            THEN 'Within 1 Hour'
        WHEN gc.adjusted_closure_minutes <= 120
            THEN '1-2 Hours'
        WHEN gc.adjusted_closure_minutes <= 360
            THEN '2-6 Hours'
        ELSE 'Above 6 Hours'
    END AS closure_time_bucket

FROM staypulse.guest_conversations gc

JOIN staypulse.bookings b
    ON gc.booking_id = b.booking_id

JOIN staypulse.communication_channels cc
    ON gc.channel_id = cc.channel_id;


-- =====================================================
-- VIEW 10: Complaint Performance
-- =====================================================

CREATE OR REPLACE VIEW staypulse.vw_complaint_performance AS

SELECT
    oc.case_id,
    oc.case_reference,
    oc.booking_id,
    b.property_id,
    ic.l1_category,
    ic.l2_category,
    oc.responsible_department,
    oc.severity,
    oc.controllability,
    oc.reported_at,
    oc.first_response_at,
    oc.resolved_at,
    oc.closed_at,
    oc.case_status,
    oc.satisfaction_score,
    oc.guest_recovery_attempted,
    oc.reopen_count,

    ROUND(
        EXTRACT(
            EPOCH FROM (
                oc.first_response_at - oc.reported_at
            )
        ) / 60, 2
    ) AS first_response_minutes,

    ROUND(
        EXTRACT(
            EPOCH FROM (
                oc.resolved_at - oc.reported_at
            )
        ) / 60, 2
    ) AS resolution_minutes,

    oc.response_sla_minutes,
    oc.resolution_sla_minutes,

    CASE
        WHEN oc.first_response_at IS NULL
            THEN 'Pending'
        WHEN EXTRACT(
            EPOCH FROM (
                oc.first_response_at - oc.reported_at
            )
        ) / 60 <= oc.response_sla_minutes
            THEN 'Within SLA'
        ELSE 'Breached'
    END AS response_sla_status,

    CASE
        WHEN oc.case_status NOT IN ('Resolved', 'Closed')
            THEN 'Pending'
        WHEN EXTRACT(
            EPOCH FROM (
                oc.resolved_at - oc.reported_at
            )
        ) / 60 <= oc.resolution_sla_minutes
            THEN 'Within SLA'
        ELSE 'Breached'
    END AS resolution_sla_status

FROM staypulse.operations_cases oc

JOIN staypulse.bookings b
    ON oc.booking_id = b.booking_id

JOIN staypulse.issue_categories ic
    ON oc.issue_category_id = ic.issue_category_id;

COMMIT;