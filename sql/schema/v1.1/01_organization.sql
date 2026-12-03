
-- =====================================================
-- Project: StayPulse
-- Version: 1.1
-- Module: 01 - Organization & Employee Hierarchy
-- Dependency: 00_initialize.sql
-- =====================================================

BEGIN;

-- =====================================================
-- TABLE 01: Countries Master
-- Grain: One row per country
-- =====================================================

CREATE TABLE staypulse.countries (

    country_id SMALLINT
        GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,

    country_code CHAR(2)
        NOT NULL UNIQUE,

    country_name VARCHAR(100)
        NOT NULL UNIQUE,

    currency_code CHAR(3)
        NOT NULL,

    default_timezone VARCHAR(100)
        NOT NULL,

    is_active BOOLEAN
        NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ
        NOT NULL DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ
        NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_country_code
        CHECK (country_code ~ '^[A-Z]{2}$'),

    CONSTRAINT chk_currency_code
        CHECK (currency_code ~ '^[A-Z]{3}$')

);

-- Automatically update modification timestamp

CREATE TRIGGER trg_countries_updated_at
BEFORE UPDATE ON staypulse.countries
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();

-- Table documentation

COMMENT ON TABLE staypulse.countries IS
'Master table containing countries in which StayPulse operates';

COMMIT;
-- =====================================================
-- Table 02: Hubs Master Table
-- Module: Organization and Employee Hierarchy
-- Database Version: 1.1
-- =====================================================

BEGIN;

CREATE TABLE staypulse.hubs (

    hub_id INTEGER
        GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,

    country_id SMALLINT NOT NULL,

    hub_code VARCHAR(20) NOT NULL,

    hub_name VARCHAR(100) NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_hubs_country
        FOREIGN KEY (country_id)
        REFERENCES staypulse.countries(country_id)
        ON DELETE RESTRICT,

    CONSTRAINT uq_hubs_code
        UNIQUE (hub_code),

    CONSTRAINT uq_hubs_country_name
        UNIQUE (country_id, hub_name),

    CONSTRAINT uq_hubs_country_hub
        UNIQUE (country_id, hub_id),

    CONSTRAINT chk_hubs_code
        CHECK (hub_code ~ '^[A-Z0-9_]+$'),

    CONSTRAINT chk_hubs_name
        CHECK (TRIM(hub_name) <> '')

);

CREATE TRIGGER trg_hubs_updated_at
BEFORE UPDATE ON staypulse.hubs
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();

COMMENT ON TABLE staypulse.hubs IS
'Master table containing operational hubs within countries';

COMMIT;
-- =====================================================
-- Table 03: Cities Master Table
-- =====================================================

BEGIN;

CREATE TABLE staypulse.cities (

    city_id INTEGER GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,

    country_id SMALLINT NOT NULL,

    hub_id INTEGER NOT NULL,

    city_code VARCHAR(20) NOT NULL UNIQUE,

    city_name VARCHAR(100) NOT NULL,

    timezone VARCHAR(100) NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_cities_country
        FOREIGN KEY (country_id)
        REFERENCES staypulse.countries(country_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_cities_country_hub
        FOREIGN KEY (country_id, hub_id)
        REFERENCES staypulse.hubs(country_id, hub_id)
        ON DELETE RESTRICT,

    CONSTRAINT uq_cities_country_name
        UNIQUE (country_id, city_name),

    CONSTRAINT chk_cities_code
        CHECK (city_code ~ '^[A-Z0-9_]+$'),

    CONSTRAINT chk_cities_name
        CHECK (TRIM(city_name) <> '')

);

CREATE INDEX idx_cities_hub
ON staypulse.cities(hub_id);

CREATE TRIGGER trg_cities_updated_at
BEFORE UPDATE ON staypulse.cities
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();

COMMENT ON TABLE staypulse.cities IS
'Master table containing cities and their operational hub mappings';

COMMIT;