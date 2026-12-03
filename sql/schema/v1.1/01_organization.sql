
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
