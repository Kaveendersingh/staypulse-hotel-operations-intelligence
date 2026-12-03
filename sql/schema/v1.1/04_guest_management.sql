-- StayPulse Database v1.1
-- Module 04: Guest Management

BEGIN;

CREATE TABLE staypulse.guests (

    guest_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    guest_code VARCHAR(30) NOT NULL UNIQUE,

    first_name VARCHAR(100) NOT NULL,

    last_name VARCHAR(100) NOT NULL,

    gender VARCHAR(20),

    date_of_birth DATE,

    nationality VARCHAR(100),

    country_of_residence VARCHAR(100),

    guest_segment VARCHAR(30) NOT NULL,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_guest_segment
        CHECK (guest_segment IN (
            'Leisure',
            'Business',
            'Family',
            'Corporate',
            'Long Stay',
            'Group'
        ))

);

CREATE TRIGGER trg_guests_updated_at
BEFORE UPDATE ON staypulse.guests
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();

COMMIT;