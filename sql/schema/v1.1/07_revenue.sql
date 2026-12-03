-- =====================================================
-- Project: StayPulse
-- Database Version: 1.1
-- Module 07: Revenue Management
-- Scope: Resume-ready MVP
-- =====================================================

BEGIN;

-- =====================================================
-- Table 17: Currency Exchange Rates
-- =====================================================

CREATE TABLE staypulse.exchange_rates (

    exchange_rate_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    rate_date DATE NOT NULL,

    currency_code CHAR(3) NOT NULL,

    usd_conversion_rate NUMERIC(18,10) NOT NULL,

    rate_source VARCHAR(100) NOT NULL
        DEFAULT 'Synthetic',

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_exchange_rate_date_currency
        UNIQUE (rate_date, currency_code),

    CONSTRAINT chk_exchange_rate
        CHECK (usd_conversion_rate > 0),

    CONSTRAINT chk_exchange_currency
        CHECK (currency_code ~ '^[A-Z]{3}$')

);


-- =====================================================
-- Table 18: Revenue Categories
-- =====================================================

CREATE TABLE staypulse.revenue_categories (

    revenue_category_id SMALLINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    category_code VARCHAR(30) NOT NULL UNIQUE,

    category_name VARCHAR(100) NOT NULL UNIQUE,

    revenue_group VARCHAR(50) NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE

);


-- =====================================================
-- Table 19: Ancillary Revenue
-- =====================================================

CREATE TABLE staypulse.ancillary_revenue (

    ancillary_revenue_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    physical_property_id INTEGER NOT NULL,

    booking_id BIGINT,

    revenue_category_id SMALLINT NOT NULL,

    service_date DATE NOT NULL,

    service_description VARCHAR(200),

    quantity INTEGER NOT NULL DEFAULT 1,

    unit_price NUMERIC(12,2) NOT NULL,

    discount_amount NUMERIC(12,2)
        NOT NULL DEFAULT 0,

    tax_amount NUMERIC(12,2)
        NOT NULL DEFAULT 0,

    net_revenue NUMERIC(16,2)
        GENERATED ALWAYS AS (
            quantity * unit_price - discount_amount
        ) STORED,

    total_amount NUMERIC(16,2)
        GENERATED ALWAYS AS (
            quantity * unit_price
            - discount_amount
            + tax_amount
        ) STORED,

    currency_code CHAR(3) NOT NULL,

    revenue_status VARCHAR(20) NOT NULL
        DEFAULT 'Recognized',

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_ancillary_property
        FOREIGN KEY (physical_property_id)
        REFERENCES staypulse.physical_properties(
            physical_property_id
        )
        ON DELETE RESTRICT,

    CONSTRAINT fk_ancillary_booking
        FOREIGN KEY (booking_id)
        REFERENCES staypulse.bookings(booking_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_ancillary_category
        FOREIGN KEY (revenue_category_id)
        REFERENCES staypulse.revenue_categories(
            revenue_category_id
        )
        ON DELETE RESTRICT,

    CONSTRAINT chk_ancillary_quantity
        CHECK (quantity > 0),

    CONSTRAINT chk_ancillary_price
        CHECK (unit_price >= 0),

    CONSTRAINT chk_ancillary_discount
        CHECK (
            discount_amount BETWEEN 0
            AND quantity * unit_price
        ),

    CONSTRAINT chk_ancillary_tax
        CHECK (tax_amount >= 0),

    CONSTRAINT chk_ancillary_currency
        CHECK (currency_code ~ '^[A-Z]{3}$'),

    CONSTRAINT chk_ancillary_status
        CHECK (revenue_status IN (
            'Pending',
            'Recognized',
            'Cancelled'
        ))

);

CREATE INDEX idx_ancillary_property_date
ON staypulse.ancillary_revenue(
    physical_property_id,
    service_date
);

CREATE INDEX idx_ancillary_booking
ON staypulse.ancillary_revenue(booking_id);

CREATE INDEX idx_ancillary_category
ON staypulse.ancillary_revenue(revenue_category_id);

CREATE TRIGGER trg_ancillary_updated_at
BEFORE UPDATE ON staypulse.ancillary_revenue
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();

COMMENT ON TABLE staypulse.exchange_rates IS
'Daily currency conversion rates from local currency to USD';

COMMENT ON TABLE staypulse.ancillary_revenue IS
'Additional service revenue from resident and non-resident guests';

COMMIT;