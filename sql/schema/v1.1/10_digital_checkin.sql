-- =====================================================
-- Project: StayPulse
-- Database Version: 1.1
-- Module 10: Digital Check-in
-- Scope: Resume-ready MVP
-- =====================================================

BEGIN;

CREATE TABLE staypulse.checkin_events (

    checkin_event_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    booking_id BIGINT NOT NULL
        REFERENCES staypulse.bookings(booking_id)
        ON DELETE RESTRICT,

    event_sequence SMALLINT NOT NULL DEFAULT 1
        CHECK (event_sequence > 0),

    event_type VARCHAR(20) NOT NULL
        CHECK (event_type IN (
            'Initial',
            'Extension'
        )),

    scheduled_checkin_at TIMESTAMPTZ NOT NULL,

    is_eligible BOOLEAN NOT NULL,

    exclusion_reason VARCHAR(100),

    link_sent_at TIMESTAMPTZ,

    form_started_at TIMESTAMPTZ,

    guest_details_completed_at TIMESTAMPTZ,

    identity_verified_at TIMESTAMPTZ,

    payment_verified_at TIMESTAMPTZ,

    terms_accepted_at TIMESTAMPTZ,

    precheckin_completed_at TIMESTAMPTZ,

    access_code_generated_at TIMESTAMPTZ,

    access_code_shared_at TIMESTAMPTZ,

    access_valid_from TIMESTAMPTZ,

    access_valid_until TIMESTAMPTZ,

    actual_checkin_at TIMESTAMPTZ,

    checkin_method VARCHAR(30)
        CHECK (checkin_method IN (
            'Digital',
            'Reception',
            'Alternative Access'
        )),

    failure_reason VARCHAR(150),

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_checkin_event
        UNIQUE (booking_id, event_sequence),

    CONSTRAINT chk_checkin_eligibility
        CHECK (
            (is_eligible AND exclusion_reason IS NULL)
            OR
            (NOT is_eligible AND exclusion_reason IS NOT NULL)
        ),

    CONSTRAINT chk_checkin_completion
        CHECK (
            precheckin_completed_at IS NULL
            OR (
                guest_details_completed_at IS NOT NULL
                AND identity_verified_at IS NOT NULL
                AND payment_verified_at IS NOT NULL
                AND terms_accepted_at IS NOT NULL
                AND precheckin_completed_at >=
                    GREATEST(
                        guest_details_completed_at,
                        identity_verified_at,
                        payment_verified_at,
                        terms_accepted_at
                    )
            )
        ),

    CONSTRAINT chk_access_validity
        CHECK (
            (
                access_valid_from IS NULL
                AND access_valid_until IS NULL
            )
            OR (
                access_valid_from IS NOT NULL
                AND access_valid_until IS NOT NULL
                AND access_valid_until > access_valid_from
            )
        ),

    CONSTRAINT chk_code_sharing
        CHECK (
            access_code_shared_at IS NULL
            OR (
                access_code_generated_at IS NOT NULL
                AND access_code_shared_at >=
                    access_code_generated_at
            )
        )

);

CREATE INDEX idx_checkin_scheduled
ON staypulse.checkin_events(scheduled_checkin_at);

CREATE INDEX idx_checkin_eligible
ON staypulse.checkin_events(scheduled_checkin_at)
WHERE is_eligible = TRUE;

CREATE TRIGGER trg_checkin_events_updated_at
BEFORE UPDATE ON staypulse.checkin_events
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();

COMMENT ON TABLE staypulse.checkin_events IS
'Event-level digital check-in adoption and access delivery tracking';

COMMIT;