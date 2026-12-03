-- =====================================================
-- Project: StayPulse
-- Database Version: 1.1
-- Module 03: Room Inventory Management
-- Scope: Resume-ready MVP
-- =====================================================

BEGIN;

-- =====================================================
-- Table 06: Room Types Master
-- =====================================================

CREATE TABLE staypulse.room_types (

    room_type_id INTEGER
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    room_type_code VARCHAR(20) NOT NULL UNIQUE,

    room_type_name VARCHAR(100) NOT NULL UNIQUE,

    standard_capacity SMALLINT NOT NULL,

    category_rank SMALLINT NOT NULL,

    description TEXT,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_room_type_capacity
        CHECK (standard_capacity > 0),

    CONSTRAINT chk_room_type_rank
        CHECK (category_rank > 0)

);

CREATE TRIGGER trg_room_types_updated_at
BEFORE UPDATE ON staypulse.room_types
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();


-- =====================================================
-- Table 07: Property Room Types
-- =====================================================

CREATE TABLE staypulse.property_room_types (

    property_room_type_id INTEGER
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    physical_property_id INTEGER NOT NULL,

    room_type_id INTEGER NOT NULL,

    total_rooms INTEGER NOT NULL,

    base_nightly_rate NUMERIC(12,2) NOT NULL,

    max_occupancy SMALLINT NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_prt_physical_property
        FOREIGN KEY (physical_property_id)
        REFERENCES staypulse.physical_properties(
            physical_property_id
        )
        ON DELETE RESTRICT,

    CONSTRAINT fk_prt_room_type
        FOREIGN KEY (room_type_id)
        REFERENCES staypulse.room_types(room_type_id)
        ON DELETE RESTRICT,

    CONSTRAINT uq_property_room_type
        UNIQUE (physical_property_id, room_type_id),

    CONSTRAINT chk_prt_total_rooms
        CHECK (total_rooms > 0),

    CONSTRAINT chk_prt_base_rate
        CHECK (base_nightly_rate > 0),

    CONSTRAINT chk_prt_max_occupancy
        CHECK (max_occupancy > 0)

);

CREATE INDEX idx_prt_room_type
ON staypulse.property_room_types(room_type_id);

CREATE TRIGGER trg_property_room_types_updated_at
BEFORE UPDATE ON staypulse.property_room_types
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();


-- =====================================================
-- Table 08: Daily Physical Property Inventory
-- =====================================================

CREATE TABLE staypulse.physical_property_inventory_daily (

    inventory_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    physical_property_id INTEGER NOT NULL,

    inventory_date DATE NOT NULL,

    crn INTEGER NOT NULL,

    blocked_rooms INTEGER NOT NULL DEFAULT 0,

    srn INTEGER GENERATED ALWAYS AS (
        crn - blocked_rooms
    ) STORED,

    brn INTEGER NOT NULL DEFAULT 0,

    urn INTEGER NOT NULL DEFAULT 0,

    available_rooms INTEGER GENERATED ALWAYS AS (
        GREATEST(crn - blocked_rooms - brn, 0)
    ) STORED,

    overbooked_rooms INTEGER GENERATED ALWAYS AS (
        GREATEST(brn - (crn - blocked_rooms), 0)
    ) STORED,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_inventory_physical_property
        FOREIGN KEY (physical_property_id)
        REFERENCES staypulse.physical_properties(
            physical_property_id
        )
        ON DELETE RESTRICT,

    CONSTRAINT uq_property_inventory_date
        UNIQUE (physical_property_id, inventory_date),

    CONSTRAINT chk_inventory_crn
        CHECK (crn > 0),

    CONSTRAINT chk_inventory_blocked_rooms
        CHECK (blocked_rooms BETWEEN 0 AND crn),

    CONSTRAINT chk_inventory_brn
        CHECK (brn >= 0),

    CONSTRAINT chk_inventory_urn
        CHECK (
            urn >= 0
            AND urn <= crn - blocked_rooms
        )

);

CREATE INDEX idx_inventory_date
ON staypulse.physical_property_inventory_daily(
    inventory_date
);

CREATE TRIGGER trg_inventory_updated_at
BEFORE UPDATE
ON staypulse.physical_property_inventory_daily
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();

COMMENT ON TABLE staypulse.room_types IS
'Standard room category reference data';

COMMENT ON TABLE staypulse.property_room_types IS
'Physical hotel room categories, capacity and local currency rates';

COMMENT ON TABLE
staypulse.physical_property_inventory_daily IS
'Daily physical hotel inventory and occupancy metrics';

COMMIT;