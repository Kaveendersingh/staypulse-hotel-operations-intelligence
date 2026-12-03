-- Project: StayPulse
-- Version: 1.1
-- Module: 00 - Database Initialization

BEGIN;

CREATE SCHEMA IF NOT EXISTS staypulse;

CREATE OR REPLACE FUNCTION staypulse.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

COMMENT ON SCHEMA staypulse IS
'StayPulse Hotel Operations Intelligence Platform';

COMMIT;