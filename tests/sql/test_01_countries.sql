
-- =====================================================
-- Project: StayPulse
-- Version: 1.1
-- Module: Countries Table Testing
-- Phase A: Data Quality Validation
-- =====================================================


-- TC-001: Verify total country count

SELECT
    'TC-001' AS test_id,
    'Country count' AS test_name,
    COUNT(*) AS actual_result,
    6 AS expected_result,
    CASE
        WHEN COUNT(*) = 6 THEN 'PASS'
        ELSE 'FAIL'
    END AS test_status
FROM staypulse.countries;


-- TC-002: Check duplicate country codes

SELECT
    'TC-002' AS test_id,
    'Duplicate country codes' AS test_name,
    COUNT(*) - COUNT(DISTINCT country_code) AS actual_result,
    0 AS expected_result,
    CASE
        WHEN COUNT(*) = COUNT(DISTINCT country_code)
        THEN 'PASS'
        ELSE 'FAIL'
    END AS test_status
FROM staypulse.countries;


-- TC-003: Check duplicate country names

SELECT
    'TC-003' AS test_id,
    'Duplicate country names' AS test_name,
    COUNT(*) - COUNT(DISTINCT country_name) AS actual_result,
    0 AS expected_result,
    CASE
        WHEN COUNT(*) = COUNT(DISTINCT country_name)
        THEN 'PASS'
        ELSE 'FAIL'
    END AS test_status
FROM staypulse.countries;


-- TC-004: Check mandatory fields

SELECT
    'TC-004' AS test_id,
    'Missing mandatory values' AS test_name,
    COUNT(*) AS actual_result,
    0 AS expected_result,
    CASE
        WHEN COUNT(*) = 0 THEN 'PASS'
        ELSE 'FAIL'
    END AS test_status
FROM staypulse.countries
WHERE country_id IS NULL
   OR country_code IS NULL
   OR country_name IS NULL
   OR currency_code IS NULL
   OR default_timezone IS NULL
   OR is_active IS NULL
   OR created_at IS NULL
   OR updated_at IS NULL;

-- =====================================================
-- Phase B: Positive Insertion Testing
-- =====================================================

BEGIN;


-- TC-005: Insert a valid country

INSERT INTO staypulse.countries (
    country_code,
    country_name,
    currency_code,
    default_timezone
)
VALUES (
    'IN',
    'India',
    'INR',
    'Asia/Kolkata'
);


-- TC-005: Verify successful insertion

SELECT
    'TC-005' AS test_id,
    'Valid country insertion' AS test_name,
    CASE
        WHEN COUNT(*) = 1 THEN 'PASS'
        ELSE 'FAIL'
    END AS test_status
FROM staypulse.countries
WHERE country_code = 'IN';


-- TC-011: Verify automatic ID generation

SELECT
    'TC-011' AS test_id,
    'Automatic ID generation' AS test_name,
    country_id AS generated_id,
    CASE
        WHEN country_id IS NOT NULL THEN 'PASS'
        ELSE 'FAIL'
    END AS test_status
FROM staypulse.countries
WHERE country_code = 'IN';


-- TC-012: Verify default active status

SELECT
    'TC-012' AS test_id,
    'Default active status' AS test_name,
    is_active AS actual_result,
    TRUE AS expected_result,
    CASE
        WHEN is_active = TRUE THEN 'PASS'
        ELSE 'FAIL'
    END AS test_status
FROM staypulse.countries
WHERE country_code = 'IN';


-- Undo temporary test data

ROLLBACK;


-- Verify original data is retained

SELECT
    COUNT(*) AS total_countries,
    CASE
        WHEN COUNT(*) = 6 THEN 'PASS'
        ELSE 'FAIL'
    END AS rollback_status
FROM staypulse.countries;

-- =====================================================
-- Phase C: Negative Constraint Testing
-- =====================================================

BEGIN;

DO $$
BEGIN

    -- TC-006: Duplicate country code

    BEGIN
        INSERT INTO staypulse.countries (
            country_code,
            country_name,
            currency_code,
            default_timezone
        )
        VALUES (
            'AE', 'Test Country', 'AED', 'Asia/Dubai'
        );

        RAISE EXCEPTION 'TC-006 FAIL: Duplicate code accepted';

    EXCEPTION
        WHEN unique_violation THEN
            RAISE NOTICE 'TC-006 PASS: Duplicate country code rejected';
    END;


    -- TC-007: Duplicate country name

    BEGIN
        INSERT INTO staypulse.countries (
            country_code,
            country_name,
            currency_code,
            default_timezone
        )
        VALUES (
            'ZZ', 'United Arab Emirates', 'AED', 'Asia/Dubai'
        );

        RAISE EXCEPTION 'TC-007 FAIL: Duplicate name accepted';

    EXCEPTION
        WHEN unique_violation THEN
            RAISE NOTICE 'TC-007 PASS: Duplicate country name rejected';
    END;


    -- TC-008: NULL country name

    BEGIN
        INSERT INTO staypulse.countries (
            country_code,
            country_name,
            currency_code,
            default_timezone
        )
        VALUES (
            'ZZ', NULL, 'USD', 'UTC'
        );

        RAISE EXCEPTION 'TC-008 FAIL: NULL country name accepted';

    EXCEPTION
        WHEN not_null_violation THEN
            RAISE NOTICE 'TC-008 PASS: NULL country name rejected';
    END;


    -- TC-009: Lowercase country code

    BEGIN
        INSERT INTO staypulse.countries (
            country_code,
            country_name,
            currency_code,
            default_timezone
        )
        VALUES (
            'zz', 'Test Country', 'USD', 'UTC'
        );

        RAISE EXCEPTION 'TC-009 FAIL: Lowercase code accepted';

    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'TC-009 PASS: Lowercase country code rejected';
    END;


    -- TC-010: Invalid currency code

    BEGIN
        INSERT INTO staypulse.countries (
            country_code,
            country_name,
            currency_code,
            default_timezone
        )
        VALUES (
            'ZZ', 'Test Country', '12A', 'UTC'
        );

        RAISE EXCEPTION 'TC-010 FAIL: Invalid currency accepted';

    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'TC-010 PASS: Invalid currency code rejected';
    END;

END;
$$;

ROLLBACK;


-- Verify original records are retained

SELECT
    COUNT(*) AS total_countries,
    CASE
        WHEN COUNT(*) = 6 THEN 'PASS'
        ELSE 'FAIL'
    END AS rollback_status
FROM staypulse.countries;

-- =====================================================
-- Phase D: Timestamp Trigger Testing
-- =====================================================

BEGIN;

-- Store original record values

CREATE TEMP TABLE country_trigger_test AS
SELECT
    country_id,
    is_active,
    created_at,
    updated_at
FROM staypulse.countries
WHERE country_code = 'AE';


-- Temporarily update the country record

UPDATE staypulse.countries
SET is_active = FALSE
WHERE country_code = 'AE';


-- TC-013: Verify automatic timestamp update

SELECT
    'TC-013' AS test_id,
    'Automatic timestamp update' AS test_name,
    t.updated_at AS old_timestamp,
    c.updated_at AS new_timestamp,
    CASE
        WHEN c.updated_at > t.updated_at
         AND c.created_at = t.created_at
         AND c.is_active = FALSE
        THEN 'PASS'
        ELSE 'FAIL'
    END AS test_status
FROM staypulse.countries c
JOIN country_trigger_test t
    ON c.country_id = t.country_id;


-- Restore original record

ROLLBACK;


-- Verify rollback

SELECT
    country_code,
    is_active,
    created_at,
    updated_at
FROM staypulse.countries
WHERE country_code = 'AE';


-- =====================================================
-- Phase E: Idempotency and Timezone Testing
-- =====================================================

BEGIN;

-- TC-014: Repeated seed data insertion

WITH inserted_rows AS (

    INSERT INTO staypulse.countries (
        country_code,
        country_name,
        currency_code,
        default_timezone
    )
    VALUES
        ('AE', 'United Arab Emirates', 'AED', 'Asia/Dubai'),
        ('SA', 'Saudi Arabia', 'SAR', 'Asia/Riyadh'),
        ('BH', 'Bahrain', 'BHD', 'Asia/Bahrain'),
        ('MY', 'Malaysia', 'MYR', 'Asia/Kuala_Lumpur'),
        ('ID', 'Indonesia', 'IDR', 'Asia/Jakarta'),
        ('TR', 'Turkey', 'TRY', 'Europe/Istanbul')

    ON CONFLICT (country_code) DO NOTHING

    RETURNING country_id
)

SELECT
    'TC-014' AS test_id,
    'Seed idempotency' AS test_name,
    COUNT(*) AS actual_result,
    0 AS expected_result,
    CASE
        WHEN COUNT(*) = 0 THEN 'PASS'
        ELSE 'FAIL'
    END AS test_status
FROM inserted_rows;


ROLLBACK;


-- TC-015: Validate timezone names

SELECT
    'TC-015' AS test_id,
    'Timezone validation' AS test_name,
    COUNT(*) AS actual_result,
    0 AS expected_result,
    CASE
        WHEN COUNT(*) = 0 THEN 'PASS'
        ELSE 'FAIL'
    END AS test_status
FROM staypulse.countries c
WHERE NOT EXISTS (
    SELECT 1
    FROM pg_timezone_names tz
    WHERE tz.name = c.default_timezone
);


-- Final database integrity verification

SELECT
    COUNT(*) AS total_countries,
    COUNT(DISTINCT country_code) AS unique_countries,
    COUNT(*) FILTER (
        WHERE is_active = TRUE
    ) AS active_countries,
    CASE
        WHEN COUNT(*) = 6
         AND COUNT(DISTINCT country_code) = 6
         AND COUNT(*) FILTER (
             WHERE is_active = TRUE
         ) = 6
        THEN 'PASS'
        ELSE 'FAIL'
    END AS final_status
FROM staypulse.countries;
