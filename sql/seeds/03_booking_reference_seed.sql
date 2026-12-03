-- StayPulse Booking Reference Data

BEGIN;

INSERT INTO staypulse.booking_sources (
    source_code,
    source_category,
    source_name,
    is_commissionable
)
VALUES
    ('BDC', 'OTA', 'Booking.com', TRUE),
    ('AGODA', 'OTA', 'Agoda', TRUE),
    ('EXPEDIA', 'OTA', 'Expedia', TRUE),
    ('TRIP', 'OTA', 'Trip.com', TRUE),
    ('WEBSITE', 'Direct Online', 'Official Website', FALSE),
    ('APP', 'Direct Online', 'Official App', FALSE),
    ('CALL', 'Direct', 'Call Centre', FALSE),
    ('WALKIN', 'Offline Direct', 'Walk-in', FALSE),
    ('OBA', 'Offline Agent', 'Offline Booking Agent', TRUE),
    ('TA', 'Travel Agent', 'Travel Agent', TRUE),
    ('CORPORATE', 'Corporate', 'Corporate Booking', FALSE),
    ('PROMOTER', 'Promoter', 'Promoter', TRUE)

ON CONFLICT (source_code) DO NOTHING;


INSERT INTO staypulse.booking_statuses (
    status_code,
    status_name,
    is_terminal
)
VALUES
    ('CONFIRMED', 'Confirmed', FALSE),
    ('CHECKED_IN', 'Checked In', FALSE),
    ('CHECKED_OUT', 'Checked Out', TRUE),
    ('CANCELLED', 'Cancelled', TRUE),
    ('NO_SHOW', 'No Show', TRUE)

ON CONFLICT (status_code) DO NOTHING;

COMMIT;