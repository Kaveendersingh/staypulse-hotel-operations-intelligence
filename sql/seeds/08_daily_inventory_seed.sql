-- =====================================================
-- Project: StayPulse
-- Module: Daily Inventory Generation
-- Historical period: Dec 2025 - Nov 2026
-- Grain: One physical property per day
-- =====================================================

BEGIN;

WITH date_calendar AS (

    SELECT generate_series(
        DATE '2025-12-01',
        DATE '2026-11-30',
        INTERVAL '1 day'
    )::date AS inventory_date

),

property_calendar AS (

    SELECT
        p.physical_property_id,
        d.inventory_date,
        p.contracted_rooms AS crn

    FROM staypulse.physical_properties p

    CROSS JOIN date_calendar d

    WHERE p.is_active = TRUE

),

booking_aggregation AS (

    SELECT
        p.physical_property_id,
        n.stay_date,

        COUNT(*) FILTER (
            WHERE n.is_booked = TRUE
        ) AS brn,

        COUNT(*) FILTER (
            WHERE n.is_occupied = TRUE
        ) AS urn

    FROM staypulse.booking_room_nights n

    JOIN staypulse.booking_items i
        ON n.booking_item_id = i.booking_item_id

    JOIN staypulse.bookings b
        ON i.booking_id = b.booking_id

    JOIN staypulse.properties p
        ON b.property_id = p.property_id

    GROUP BY
        p.physical_property_id,
        n.stay_date

),

inventory_data AS (

    SELECT
        pc.physical_property_id,
        pc.inventory_date,
        pc.crn,

        COALESCE(ba.brn, 0)::integer AS brn,

        COALESCE(ba.urn, 0)::integer AS urn

    FROM property_calendar pc

    LEFT JOIN booking_aggregation ba
        ON pc.physical_property_id =
           ba.physical_property_id

        AND pc.inventory_date = ba.stay_date

)

INSERT INTO staypulse.physical_property_inventory_daily (
    physical_property_id,
    inventory_date,
    crn,
    blocked_rooms,
    brn,
    urn
)

SELECT
    physical_property_id,
    inventory_date,
    crn,

    LEAST(
        MOD(
            physical_property_id
            + EXTRACT(DOY FROM inventory_date)::integer,
            5
        ),
        GREATEST(crn - urn, 0)
    ) AS blocked_rooms,

    brn,
    urn

FROM inventory_data

ON CONFLICT (
    physical_property_id,
    inventory_date
)

DO UPDATE SET

    crn = EXCLUDED.crn,
    blocked_rooms = EXCLUDED.blocked_rooms,
    brn = EXCLUDED.brn,
    urn = EXCLUDED.urn;

COMMIT;