-- =====================================================
-- Project: StayPulse
-- Database Version: 1.1
-- Seed 02: Hubs Master Data
-- Data Type: Synthetic Operational Reference Data
-- =====================================================

BEGIN;

INSERT INTO staypulse.hubs (
    country_id,
    hub_code,
    hub_name
)
SELECT
    c.country_id,
    h.hub_code,
    h.hub_name
FROM (
    VALUES
        -- United Arab Emirates
        ('AE', 'AE_DXB', 'Dubai Hub'),
        ('AE', 'AE_AUH', 'Abu Dhabi Hub'),
        ('AE', 'AE_NE', 'Northern Emirates Hub'),

        -- Saudi Arabia
        ('SA', 'SA_RYD', 'Riyadh Hub'),
        ('SA', 'SA_JED', 'Jeddah Hub'),
        ('SA', 'SA_EAST', 'Eastern Region Hub'),
        ('SA', 'SA_WEST', 'Western Region Hub'),

        -- Bahrain
        ('BH', 'BH_CENTRAL', 'Central Bahrain Hub'),

        -- Malaysia
        ('MY', 'MY_CENTRAL', 'Central Malaysia Hub'),
        ('MY', 'MY_NORTH', 'Northern Malaysia Hub'),
        ('MY', 'MY_SOUTH', 'Southern Malaysia Hub'),

        -- Indonesia
        ('ID', 'ID_JKT', 'Jakarta Hub'),
        ('ID', 'ID_BALI', 'Bali Hub'),
        ('ID', 'ID_JAVA', 'Java Regional Hub'),
        ('ID', 'ID_SUM', 'Sumatra Hub'),

        -- Turkey
        ('TR', 'TR_IST', 'Istanbul Hub'),
        ('TR', 'TR_ANK', 'Ankara Hub'),
        ('TR', 'TR_ANT', 'Antalya Hub')

) AS h (
    country_code,
    hub_code,
    hub_name
)

INNER JOIN staypulse.countries AS c
    ON c.country_code = h.country_code

ON CONFLICT (hub_code) DO NOTHING;

COMMIT;