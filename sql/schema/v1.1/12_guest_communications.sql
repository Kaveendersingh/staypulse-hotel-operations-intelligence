-- =====================================================
-- Project: StayPulse
-- Database Version: 1.1
-- Module 12: Guest Communications
-- Scope: Resume-ready MVP
-- =====================================================

BEGIN;

-- =====================================================
-- Table 30: Communication Channels
-- =====================================================

CREATE TABLE staypulse.communication_channels (

    channel_id SMALLINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    channel_code VARCHAR(30) NOT NULL UNIQUE,

    channel_name VARCHAR(100) NOT NULL UNIQUE,

    supports_automation BOOLEAN NOT NULL
        DEFAULT TRUE,

    is_active BOOLEAN NOT NULL DEFAULT TRUE

);


-- =====================================================
-- Table 31: Communication Templates
-- =====================================================

CREATE TABLE staypulse.communication_templates (

    template_id INTEGER
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    template_code VARCHAR(50) NOT NULL UNIQUE,

    template_name VARCHAR(150) NOT NULL,

    trigger_event VARCHAR(100) NOT NULL,

    journey_stage VARCHAR(30) NOT NULL
        CHECK (journey_stage IN (
            'Booking',
            'Pre-arrival',
            'Arrival',
            'During Stay',
            'Departure',
            'Post-stay'
        )),

    template_body TEXT NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP

);


-- =====================================================
-- Table 32: Guest Communications
-- One row per message per channel
-- =====================================================

CREATE TABLE staypulse.guest_communications (

    communication_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    booking_id BIGINT NOT NULL
        REFERENCES staypulse.bookings(booking_id)
        ON DELETE RESTRICT,

    checkin_event_id BIGINT
        REFERENCES staypulse.checkin_events(checkin_event_id)
        ON DELETE RESTRICT,

    channel_id SMALLINT NOT NULL
        REFERENCES staypulse.communication_channels(channel_id)
        ON DELETE RESTRICT,

    template_id INTEGER
        REFERENCES staypulse.communication_templates(template_id)
        ON DELETE RESTRICT,

    message_reference VARCHAR(100) NOT NULL UNIQUE,

    idempotency_key VARCHAR(200) NOT NULL UNIQUE,

    communication_direction VARCHAR(20) NOT NULL
        CHECK (communication_direction IN (
            'Inbound',
            'Outbound'
        )),

    sender_type VARCHAR(20) NOT NULL
        CHECK (sender_type IN (
            'Guest',
            'Human',
            'AI',
            'System'
        )),

    message_content TEXT,

    scheduled_at TIMESTAMPTZ,

    sent_at TIMESTAMPTZ,

    delivered_at TIMESTAMPTZ,

    read_at TIMESTAMPTZ,

    delivery_status VARCHAR(20) NOT NULL
        CHECK (delivery_status IN (
            'Scheduled',
            'Sent',
            'Delivered',
            'Read',
            'Failed',
            'Cancelled',
            'Received'
        )),

    failure_reason VARCHAR(150),

    retry_count SMALLINT NOT NULL DEFAULT 0
        CHECK (retry_count >= 0),

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_message_delivery_time
        CHECK (
            delivered_at IS NULL
            OR (
                sent_at IS NOT NULL
                AND delivered_at >= sent_at
            )
        ),

    CONSTRAINT chk_message_read_time
        CHECK (
            read_at IS NULL
            OR (
                delivered_at IS NOT NULL
                AND read_at >= delivered_at
            )
        ),

    CONSTRAINT chk_message_sent_status
        CHECK (
            delivery_status NOT IN (
                'Sent', 'Delivered', 'Read'
            )
            OR sent_at IS NOT NULL
        ),

    CONSTRAINT chk_message_delivered_status
        CHECK (
            delivery_status NOT IN (
                'Delivered', 'Read'
            )
            OR delivered_at IS NOT NULL
        ),

    CONSTRAINT chk_message_read_status
        CHECK (
            delivery_status <> 'Read'
            OR read_at IS NOT NULL
        )

);

CREATE INDEX idx_communications_booking
ON staypulse.guest_communications(booking_id);

CREATE INDEX idx_communications_channel
ON staypulse.guest_communications(channel_id);

CREATE INDEX idx_communications_sent
ON staypulse.guest_communications(sent_at);

CREATE INDEX idx_communications_status
ON staypulse.guest_communications(delivery_status);

CREATE TRIGGER trg_guest_communications_updated_at
BEFORE UPDATE ON staypulse.guest_communications
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();


-- =====================================================
-- Table 33: Guest Conversations
-- One row per guest query or conversation
-- =====================================================

CREATE TABLE staypulse.guest_conversations (

    conversation_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    conversation_reference VARCHAR(50)
        NOT NULL UNIQUE,

    booking_id BIGINT NOT NULL
        REFERENCES staypulse.bookings(booking_id)
        ON DELETE RESTRICT,

    channel_id SMALLINT NOT NULL
        REFERENCES staypulse.communication_channels(channel_id)
        ON DELETE RESTRICT,

    case_id BIGINT
        REFERENCES staypulse.operations_cases(case_id)
        ON DELETE RESTRICT,

    query_category VARCHAR(50) NOT NULL
        CHECK (query_category IN (
            'General Information',
            'Pre-check-in Assistance',
            'Payment Assistance',
            'Room Access',
            'Service Request',
            'Complaint',
            'Refund Request',
            'Emergency',
            'Other'
        )),

    query_description TEXT NOT NULL,

    handling_type VARCHAR(20) NOT NULL
        CHECK (handling_type IN (
            'AI',
            'Human',
            'Hybrid'
        )),

    ai_confidence_score NUMERIC(5,4)
        CHECK (ai_confidence_score BETWEEN 0 AND 1),

    handover_required BOOLEAN NOT NULL
        DEFAULT FALSE,

    handover_reason VARCHAR(150),

    handover_at TIMESTAMPTZ,

    opened_at TIMESTAMPTZ NOT NULL,

    first_response_at TIMESTAMPTZ,

    closed_at TIMESTAMPTZ,

    sla_paused_minutes INTEGER NOT NULL DEFAULT 0
        CHECK (sla_paused_minutes >= 0),

    response_sla_minutes INTEGER NOT NULL DEFAULT 15
        CHECK (response_sla_minutes > 0),

    closure_sla_minutes INTEGER NOT NULL DEFAULT 60
        CHECK (closure_sla_minutes > 0),

    first_response_minutes NUMERIC(12,2)
        GENERATED ALWAYS AS (
            EXTRACT(
                EPOCH FROM (first_response_at - opened_at)
            ) / 60
        ) STORED,

    actual_closure_minutes NUMERIC(12,2)
        GENERATED ALWAYS AS (
            EXTRACT(
                EPOCH FROM (closed_at - opened_at)
            ) / 60
        ) STORED,

    adjusted_closure_minutes NUMERIC(12,2)
        GENERATED ALWAYS AS (
            CASE
                WHEN closed_at IS NULL THEN NULL
                ELSE GREATEST(
                    EXTRACT(
                        EPOCH FROM (closed_at - opened_at)
                    ) / 60 - sla_paused_minutes,
                    0
                )
            END
        ) STORED,

    conversation_status VARCHAR(30) NOT NULL
        DEFAULT 'Open'
        CHECK (conversation_status IN (
            'Open',
            'In Progress',
            'Awaiting Guest',
            'Closed',
            'Reopened'
        )),

    closure_reason VARCHAR(150),

    guest_satisfaction_score SMALLINT
        CHECK (guest_satisfaction_score BETWEEN 1 AND 5),

    reopen_count INTEGER NOT NULL DEFAULT 0
        CHECK (reopen_count >= 0),

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_conversation_response
        CHECK (
            first_response_at IS NULL
            OR first_response_at >= opened_at
        ),

    CONSTRAINT chk_conversation_closure
        CHECK (
            closed_at IS NULL
            OR (
                first_response_at IS NOT NULL
                AND closed_at >= first_response_at
            )
        ),

    CONSTRAINT chk_conversation_closed_status
        CHECK (
            conversation_status <> 'Closed'
            OR closed_at IS NOT NULL
        ),

    CONSTRAINT chk_conversation_handover
        CHECK (
            NOT handover_required
            OR handover_reason IS NOT NULL
        ),

    CONSTRAINT chk_conversation_handover_time
        CHECK (
            handover_at IS NULL
            OR (
                handover_required
                AND handover_at >= opened_at
            )
        ),

    CONSTRAINT chk_conversation_pause
        CHECK (
            closed_at IS NULL
            OR sla_paused_minutes <=
                EXTRACT(
                    EPOCH FROM (closed_at - opened_at)
                ) / 60
        ),

    CONSTRAINT chk_emergency_sla
        CHECK (
            query_category <> 'Emergency'
            OR sla_paused_minutes = 0
        )

);

CREATE INDEX idx_conversations_booking
ON staypulse.guest_conversations(booking_id);

CREATE INDEX idx_conversations_opened
ON staypulse.guest_conversations(opened_at);

CREATE INDEX idx_conversations_status
ON staypulse.guest_conversations(conversation_status);

CREATE INDEX idx_conversations_category
ON staypulse.guest_conversations(query_category);

CREATE TRIGGER trg_guest_conversations_updated_at
BEFORE UPDATE ON staypulse.guest_conversations
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();

COMMIT;