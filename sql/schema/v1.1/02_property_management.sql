-- =====================================================
-- Project: StayPulse
-- Database Version: 1.1
-- Module 02: Property Management
-- Scope: Resume-ready MVP
-- =====================================================

BEGIN;

-- =====================================================
-- Table 04: Physical Properties
-- =====================================================

CREATE TABLE staypulse.physical_properties (

    physical_property_id INTEGER
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    city_id INTEGER NOT NULL,

    physical_property_code VARCHAR(30)
        NOT NULL UNIQUE,

    property_name VARCHAR(150) NOT NULL,

    property_type VARCHAR(30) NOT NULL,

    star_rating SMALLINT,

    contracted_rooms INTEGER NOT NULL,

    total_floors SMALLINT NOT NULL,

    operating_model VARCHAR(40) NOT NULL,

    onboarding_date DATE NOT NULL,

    standard_checkin_time TIME NOT NULL
        DEFAULT '14:00:00',

    standard_checkout_time TIME NOT NULL
        DEFAULT '12:00:00',

    smart_lock_enabled BOOLEAN NOT NULL
        DEFAULT FALSE,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_physical_property_city
        FOREIGN KEY (city_id)
        REFERENCES staypulse.cities(city_id)
        ON DELETE RESTRICT,

    CONSTRAINT chk_property_type
        CHECK (property_type IN (
            'Hotel',
            'Resort',
            'Apartment',
            'Guest House',
            'Serviced Apartment'
        )),

    CONSTRAINT chk_star_rating
        CHECK (star_rating BETWEEN 1 AND 5),

    CONSTRAINT chk_contracted_rooms
        CHECK (contracted_rooms > 0),

    CONSTRAINT chk_total_floors
        CHECK (total_floors > 0),

    CONSTRAINT chk_operating_model
        CHECK (operating_model IN (
            'Owned',
            'Fixed Lease',
            'Revenue Share',
            'Minimum Guarantee + Revenue Share',
            'Franchise',
            'Management Contract'
        ))

);

CREATE INDEX idx_physical_properties_city
ON staypulse.physical_properties(city_id);

CREATE TRIGGER trg_physical_properties_updated_at
BEFORE UPDATE ON staypulse.physical_properties
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();


-- =====================================================
-- Table 05: Commercial Property Listings
-- =====================================================

CREATE TABLE staypulse.properties (

    property_id INTEGER
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    physical_property_id INTEGER NOT NULL,

    property_code VARCHAR(30)
        NOT NULL UNIQUE,

    property_name VARCHAR(150) NOT NULL,

    brand_name VARCHAR(100) NOT NULL,

    listing_type VARCHAR(10) NOT NULL
        DEFAULT 'Main',

    listing_start_date DATE NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_property_physical_property
        FOREIGN KEY (physical_property_id)
        REFERENCES staypulse.physical_properties(
            physical_property_id
        )
        ON DELETE RESTRICT,

    CONSTRAINT chk_listing_type
        CHECK (listing_type IN ('Main', 'Dual'))

);

CREATE INDEX idx_properties_physical_property
ON staypulse.properties(physical_property_id);

-- Maximum one active Main listing per physical hotel

CREATE UNIQUE INDEX uq_active_main_listing
ON staypulse.properties(physical_property_id)
WHERE listing_type = 'Main'
AND is_active = TRUE;

CREATE TRIGGER trg_properties_updated_at
BEFORE UPDATE ON staypulse.properties
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();

COMMENT ON TABLE staypulse.physical_properties IS
'Physical hotels with shared room inventory and operational attributes';

COMMENT ON TABLE staypulse.properties IS
'Commercial property listings mapped to physical hotels';

COMMIT;