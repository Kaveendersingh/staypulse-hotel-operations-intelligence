
-- =====================================================
-- Project: StayPulse
-- Version: 1.1
-- Module: Countries Master Data
-- Dependency: 01_organization.sql (countries table)
-- =====================================================

BEGIN;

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

ON CONFLICT (country_code) DO NOTHING;

COMMIT;
