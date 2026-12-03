-- =====================================================
-- Project: StayPulse
-- Database Version: 1.1
-- Module 05: Booking Management
-- Scope: Resume-ready MVP
-- =====================================================

BEGIN;

-- =====================================================
-- Table 10: Booking Sources
-- =====================================================

CREATE TABLE staypulse.booking_sources (

    booking_source_id SMALLINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    source_code VARCHAR(30) NOT NULL UNIQUE,

    source_category VARCHAR(50) NOT NULL,

    source_name VARCHAR(100) NOT NULL UNIQUE,

    is_commissionable BOOLEAN NOT NULL DEFAULT FALSE,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP

);


-- =====================================================
-- Table 11: Booking Statuses
-- =====================================================

CREATE TABLE staypulse.booking_statuses (

    booking_status_id SMALLINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    status_code VARCHAR(30) NOT NULL UNIQUE,

    status_name VARCHAR(50) NOT NULL UNIQUE,

    is_terminal BOOLEAN NOT NULL DEFAULT FALSE

);


-- =====================================================
-- Table 12: Bookings
-- =====================================================

CREATE TABLE staypulse.bookings (

    booking_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    invoice_number VARCHAR(30) NOT NULL UNIQUE,

    property_id INTEGER NOT NULL,

    guest_id BIGINT NOT NULL,

    booking_source_id SMALLINT NOT NULL,

    booking_status_id SMALLINT NOT NULL,

    parent_booking_id BIGINT,

    booking_created_at TIMESTAMPTZ NOT NULL,

    checkin_date DATE NOT NULL,

    checkout_date DATE NOT NULL,

    actual_checkin_at TIMESTAMPTZ,

    actual_checkout_at TIMESTAMPTZ,

    length_of_stay INTEGER
        GENERATED ALWAYS AS (
            checkout_date - checkin_date
        ) STORED,

    adults SMALLINT NOT NULL DEFAULT 1,

    children SMALLINT NOT NULL DEFAULT 0,

    currency_code CHAR(3) NOT NULL,

    total_booking_value NUMERIC(14,2) NOT NULL,

    commission_rate NUMERIC(5,2)
        NOT NULL DEFAULT 0,

    cancellation_reason TEXT,

    cancelled_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_booking_property
        FOREIGN KEY (property_id)
        REFERENCES staypulse.properties(property_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_booking_guest
        FOREIGN KEY (guest_id)
        REFERENCES staypulse.guests(guest_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_booking_source
        FOREIGN KEY (booking_source_id)
        REFERENCES staypulse.booking_sources(
            booking_source_id
        )
        ON DELETE RESTRICT,

    CONSTRAINT fk_booking_status
        FOREIGN KEY (booking_status_id)
        REFERENCES staypulse.booking_statuses(
            booking_status_id
        )
        ON DELETE RESTRICT,

    CONSTRAINT fk_booking_parent
        FOREIGN KEY (parent_booking_id)
        REFERENCES staypulse.bookings(booking_id)
        ON DELETE RESTRICT,

    CONSTRAINT chk_booking_dates
        CHECK (checkout_date > checkin_date),

    CONSTRAINT chk_booking_adults
        CHECK (adults > 0),

    CONSTRAINT chk_booking_children
        CHECK (children >= 0),

    CONSTRAINT chk_booking_value
        CHECK (total_booking_value >= 0),

    CONSTRAINT chk_booking_commission
        CHECK (commission_rate BETWEEN 0 AND 100),

    CONSTRAINT chk_booking_currency
        CHECK (currency_code ~ '^[A-Z]{3}$'),

    CONSTRAINT chk_booking_actual_dates
        CHECK (
            actual_checkout_at IS NULL
            OR (
                actual_checkin_at IS NOT NULL
                AND actual_checkout_at >= actual_checkin_at
            )
        ),

    CONSTRAINT chk_booking_parent
        CHECK (parent_booking_id <> booking_id)

);

CREATE INDEX idx_bookings_property
ON staypulse.bookings(property_id);

CREATE INDEX idx_bookings_guest
ON staypulse.bookings(guest_id);

CREATE INDEX idx_bookings_checkin
ON staypulse.bookings(checkin_date);

CREATE INDEX idx_bookings_checkout
ON staypulse.bookings(checkout_date);

CREATE INDEX idx_bookings_source
ON staypulse.bookings(booking_source_id);

CREATE INDEX idx_bookings_status
ON staypulse.bookings(booking_status_id);

CREATE INDEX idx_bookings_created
ON staypulse.bookings(booking_created_at);

CREATE INDEX idx_bookings_parent
ON staypulse.bookings(parent_booking_id);

CREATE TRIGGER trg_bookings_updated_at
BEFORE UPDATE ON staypulse.bookings
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();


-- =====================================================
-- Table 13: Booking Items
-- One record per booked room
-- =====================================================

CREATE TABLE staypulse.booking_items (

    booking_item_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    booking_id BIGINT NOT NULL,

    property_room_type_id INTEGER NOT NULL,

    room_sequence SMALLINT NOT NULL,

    adults SMALLINT NOT NULL DEFAULT 1,

    children SMALLINT NOT NULL DEFAULT 0,

    item_status VARCHAR(30) NOT NULL,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_booking_item_booking
        FOREIGN KEY (booking_id)
        REFERENCES staypulse.bookings(booking_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_booking_item_room_type
        FOREIGN KEY (property_room_type_id)
        REFERENCES staypulse.property_room_types(
            property_room_type_id
        )
        ON DELETE RESTRICT,

    CONSTRAINT uq_booking_room_sequence
        UNIQUE (booking_id, room_sequence),

    CONSTRAINT chk_room_sequence
        CHECK (room_sequence > 0),

    CONSTRAINT chk_item_adults
        CHECK (adults > 0),

    CONSTRAINT chk_item_children
        CHECK (children >= 0),

    CONSTRAINT chk_booking_item_status
        CHECK (item_status IN (
            'Confirmed',
            'Checked In',
            'Checked Out',
            'Cancelled',
            'No Show'
        ))

);

CREATE INDEX idx_booking_items_room_type
ON staypulse.booking_items(property_room_type_id);

CREATE TRIGGER trg_booking_items_updated_at
BEFORE UPDATE ON staypulse.booking_items
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();


-- =====================================================
-- Table 14: Booking Room Nights
-- One record per booked room per stay date
-- =====================================================

CREATE TABLE staypulse.booking_room_nights (

    room_night_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    booking_item_id BIGINT NOT NULL,

    stay_date DATE NOT NULL,

    nightly_rate NUMERIC(12,2) NOT NULL,

    discount_amount NUMERIC(12,2)
        NOT NULL DEFAULT 0,

    tax_amount NUMERIC(12,2)
        NOT NULL DEFAULT 0,

    net_room_amount NUMERIC(12,2)
        GENERATED ALWAYS AS (
            nightly_rate - discount_amount
        ) STORED,

    total_night_amount NUMERIC(12,2)
        GENERATED ALWAYS AS (
            nightly_rate - discount_amount + tax_amount
        ) STORED,

    is_booked BOOLEAN NOT NULL DEFAULT TRUE,

    is_occupied BOOLEAN NOT NULL DEFAULT FALSE,

    recognized_room_revenue NUMERIC(12,2)
        GENERATED ALWAYS AS (
            CASE
                WHEN is_occupied = TRUE
                THEN nightly_rate - discount_amount
                ELSE 0
            END
        ) STORED,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_room_night_booking_item
        FOREIGN KEY (booking_item_id)
        REFERENCES staypulse.booking_items(
            booking_item_id
        )
        ON DELETE RESTRICT,

    CONSTRAINT uq_booking_item_stay_date
        UNIQUE (booking_item_id, stay_date),

    CONSTRAINT chk_nightly_rate
        CHECK (nightly_rate >= 0),

    CONSTRAINT chk_nightly_discount
        CHECK (
            discount_amount BETWEEN 0 AND nightly_rate
        ),

    CONSTRAINT chk_nightly_tax
        CHECK (tax_amount >= 0),

    CONSTRAINT chk_room_night_occupancy
        CHECK (NOT is_occupied OR is_booked)

);

CREATE INDEX idx_room_nights_stay_date
ON staypulse.booking_room_nights(stay_date);

COMMIT;