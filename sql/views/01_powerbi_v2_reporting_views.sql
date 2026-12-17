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
        SUM(rn.recognized_room_revenue)
            AS recognized_room_revenue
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
    COALESCE(i.booked_rooms, 0::bigint) AS booked_rooms,
    COALESCE(n.booked_room_nights, 0::bigint) AS booked_room_nights,
    COALESCE(n.used_room_nights, 0::bigint) AS used_room_nights,
    COALESCE(n.recognized_room_revenue, 0::numeric)
        AS recognized_room_revenue,
    b.actual_checkin_at,
    b.actual_checkout_at
FROM staypulse.bookings b
JOIN staypulse.booking_sources bs
    ON b.booking_source_id = bs.booking_source_id
JOIN staypulse.booking_statuses st
    ON b.booking_status_id = st.booking_status_id
LEFT JOIN item_summary i
    ON b.booking_id = i.booking_id
LEFT JOIN night_summary n
    ON b.booking_id = n.booking_id;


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
        EXTRACT(EPOCH FROM r.response_at - r.review_at)
        / 3600::numeric, 2
    ) AS response_hours,

    b.actual_checkout_at,

    ROUND(
        EXTRACT(EPOCH FROM r.review_at - b.actual_checkout_at)
        / 3600::numeric, 4
    ) AS review_delay_hours,

    (
        r.review_at >= b.actual_checkout_at
        AND r.review_at <=
            b.actual_checkout_at + INTERVAL '72 hours'
    ) AS review_within_72h

FROM staypulse.reviews r
JOIN staypulse.bookings b
    ON r.booking_id = b.booking_id
JOIN staypulse.review_sources rs
    ON r.review_source_id = rs.review_source_id;
