-- =====================================================
-- Project: StayPulse
-- Database Version: 1.1
-- Module 11: Smart Lock Management
-- Scope: Resume-ready MVP
-- =====================================================

BEGIN;

-- =====================================================
-- Table 27: Smart Lock Asset Master
-- =====================================================

CREATE TABLE staypulse.smart_locks (

    lock_id INTEGER
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    physical_property_id INTEGER NOT NULL
        REFERENCES staypulse.physical_properties(
            physical_property_id
        )
        ON DELETE RESTRICT,

    lock_code VARCHAR(50) NOT NULL UNIQUE,

    room_number VARCHAR(20) NOT NULL,

    manufacturer VARCHAR(100) NOT NULL,

    model_name VARCHAR(100) NOT NULL,

    serial_number VARCHAR(100) NOT NULL UNIQUE,

    bridge_code VARCHAR(50),

    installation_date DATE,

    configuration_date DATE,

    mapping_date DATE,

    go_live_date DATE,

    warranty_expiry_date DATE,

    battery_level SMALLINT
        CHECK (battery_level BETWEEN 0 AND 100),

    bridge_status VARCHAR(20) NOT NULL
        DEFAULT 'Unknown'
        CHECK (bridge_status IN (
            'Online',
            'Offline',
            'Unknown'
        )),

    operational_status VARCHAR(30) NOT NULL
        CHECK (operational_status IN (
            'Pending Installation',
            'Installed',
            'Configured',
            'Live',
            'Maintenance',
            'Decommissioned'
        )),

    last_maintenance_at TIMESTAMPTZ,

    last_telemetry_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_lock_live_date
        CHECK (
            operational_status <> 'Live'
            OR go_live_date IS NOT NULL
        )

);

CREATE UNIQUE INDEX uq_active_room_lock
ON staypulse.smart_locks(
    physical_property_id,
    room_number
)
WHERE operational_status <> 'Decommissioned';

CREATE INDEX idx_locks_property
ON staypulse.smart_locks(physical_property_id);

CREATE INDEX idx_locks_status
ON staypulse.smart_locks(operational_status);

CREATE TRIGGER trg_smart_locks_updated_at
BEFORE UPDATE ON staypulse.smart_locks
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();


-- =====================================================
-- Table 28: Smart Lock Events
-- =====================================================

CREATE TABLE staypulse.smart_lock_events (

    lock_event_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    lock_id INTEGER NOT NULL
        REFERENCES staypulse.smart_locks(lock_id)
        ON DELETE RESTRICT,

    booking_item_id BIGINT
        REFERENCES staypulse.booking_items(booking_item_id)
        ON DELETE RESTRICT,

    checkin_event_id BIGINT
        REFERENCES staypulse.checkin_events(checkin_event_id)
        ON DELETE RESTRICT,

    event_type VARCHAR(40) NOT NULL
        CHECK (event_type IN (
            'Access Attempt',
            'Code Generation',
            'Code Sharing',
            'Code Revocation',
            'Battery Reading',
            'Bridge Online',
            'Bridge Offline',
            'Alternative Access'
        )),

    event_status VARCHAR(20) NOT NULL
        CHECK (event_status IN (
            'Success',
            'Failure',
            'Warning',
            'Informational'
        )),

    event_at TIMESTAMPTZ NOT NULL,

    battery_level SMALLINT
        CHECK (battery_level BETWEEN 0 AND 100),

    failure_reason VARCHAR(150),

    event_description TEXT,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP

);

CREATE INDEX idx_lock_events_lock_date
ON staypulse.smart_lock_events(lock_id, event_at);

CREATE INDEX idx_lock_events_type
ON staypulse.smart_lock_events(event_type);

CREATE INDEX idx_lock_events_checkin
ON staypulse.smart_lock_events(checkin_event_id);


-- =====================================================
-- Table 29: Smart Lock Maintenance
-- =====================================================

CREATE TABLE staypulse.smart_lock_maintenance (

    maintenance_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    lock_id INTEGER NOT NULL
        REFERENCES staypulse.smart_locks(lock_id)
        ON DELETE RESTRICT,

    maintenance_type VARCHAR(40) NOT NULL
        CHECK (maintenance_type IN (
            'Battery Replacement',
            'Bridge Troubleshooting',
            'Hardware Repair',
            'Lock Replacement',
            'Preventive Inspection',
            'Guest Access Failure'
        )),

    maintenance_category VARCHAR(20) NOT NULL
        CHECK (maintenance_category IN (
            'Preventive',
            'Reactive'
        )),

    priority VARCHAR(20) NOT NULL
        CHECK (priority IN (
            'Low',
            'Medium',
            'High',
            'Critical'
        )),

    reported_at TIMESTAMPTZ NOT NULL,

    assigned_at TIMESTAMPTZ,

    completed_at TIMESTAMPTZ,

    sla_minutes INTEGER NOT NULL
        CHECK (sla_minutes > 0),

    responsible_department VARCHAR(100) NOT NULL,

    maintenance_status VARCHAR(20) NOT NULL
        DEFAULT 'Open'
        CHECK (maintenance_status IN (
            'Open',
            'In Progress',
            'Completed',
            'Cancelled'
        )),

    battery_before SMALLINT
        CHECK (battery_before BETWEEN 0 AND 100),

    battery_after SMALLINT
        CHECK (battery_after BETWEEN 0 AND 100),

    resolution_notes TEXT,

    maintenance_cost NUMERIC(12,2)
        NOT NULL DEFAULT 0
        CHECK (maintenance_cost >= 0),

    currency_code CHAR(3) NOT NULL
        CHECK (currency_code ~ '^[A-Z]{3}$'),

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_maintenance_assignment
        CHECK (
            assigned_at IS NULL
            OR assigned_at >= reported_at
        ),

    CONSTRAINT chk_maintenance_completion
        CHECK (
            completed_at IS NULL
            OR (
                completed_at >= reported_at
                AND (
                    assigned_at IS NULL
                    OR completed_at >= assigned_at
                )
            )
        ),

    CONSTRAINT chk_maintenance_status
        CHECK (
            maintenance_status <> 'Completed'
            OR completed_at IS NOT NULL
        )

);

CREATE INDEX idx_maintenance_lock
ON staypulse.smart_lock_maintenance(lock_id);

CREATE INDEX idx_maintenance_reported
ON staypulse.smart_lock_maintenance(reported_at);

CREATE INDEX idx_maintenance_status
ON staypulse.smart_lock_maintenance(maintenance_status);

CREATE TRIGGER trg_smart_lock_maintenance_updated_at
BEFORE UPDATE ON staypulse.smart_lock_maintenance
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();

COMMIT;