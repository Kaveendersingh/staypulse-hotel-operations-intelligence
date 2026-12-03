-- =====================================================
-- Project: StayPulse
-- Database Version: 1.1
-- Module 08: Reviews, Complaints and RCA
-- Scope: Resume-ready MVP
-- =====================================================

BEGIN;

-- =====================================================
-- Table 20: Review Sources
-- =====================================================

CREATE TABLE staypulse.review_sources (

    review_source_id SMALLINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    source_code VARCHAR(30) NOT NULL UNIQUE,

    source_name VARCHAR(100) NOT NULL UNIQUE,

    max_rating NUMERIC(4,2) NOT NULL
        CHECK (max_rating > 0),

    is_active BOOLEAN NOT NULL DEFAULT TRUE

);


-- =====================================================
-- Table 21: Issue Categories
-- =====================================================

CREATE TABLE staypulse.issue_categories (

    issue_category_id INTEGER
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    l1_category VARCHAR(100) NOT NULL,

    l2_category VARCHAR(100) NOT NULL,

    default_department VARCHAR(100) NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    CONSTRAINT uq_issue_category
        UNIQUE (l1_category, l2_category)

);


-- =====================================================
-- Table 22: Guest Reviews
-- =====================================================

CREATE TABLE staypulse.reviews (

    review_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    booking_id BIGINT NOT NULL
        REFERENCES staypulse.bookings(booking_id)
        ON DELETE RESTRICT,

    review_source_id SMALLINT NOT NULL
        REFERENCES staypulse.review_sources(review_source_id)
        ON DELETE RESTRICT,

    external_review_reference VARCHAR(100) NOT NULL,

    original_rating NUMERIC(4,2) NOT NULL,

    rating_scale NUMERIC(4,2) NOT NULL
        CHECK (rating_scale > 0),

    normalized_rating NUMERIC(5,2)
        GENERATED ALWAYS AS (
            original_rating / rating_scale * 10
        ) STORED,

    rating_category VARCHAR(20)
        GENERATED ALWAYS AS (
            CASE
                WHEN ROUND(
                    original_rating / rating_scale * 10, 2
                ) < 5 THEN 'Unhappy'

                WHEN ROUND(
                    original_rating / rating_scale * 10, 2
                ) < 8 THEN 'Neutral'

                ELSE 'Positive'
            END
        ) STORED,

    review_headline VARCHAR(250),

    positive_feedback TEXT,

    negative_feedback TEXT,

    review_language VARCHAR(30),

    review_at TIMESTAMPTZ NOT NULL,

    response_at TIMESTAMPTZ,

    response_text TEXT,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_external_review
        UNIQUE (
            review_source_id,
            external_review_reference
        ),

    CONSTRAINT chk_review_rating
        CHECK (
            original_rating BETWEEN 0 AND rating_scale
        ),

    CONSTRAINT chk_review_response
        CHECK (
            response_at IS NULL
            OR response_at >= review_at
        )

);

CREATE INDEX idx_reviews_booking
ON staypulse.reviews(booking_id);

CREATE INDEX idx_reviews_date
ON staypulse.reviews(review_at);

CREATE INDEX idx_reviews_category
ON staypulse.reviews(rating_category);

CREATE TRIGGER trg_reviews_updated_at
BEFORE UPDATE ON staypulse.reviews
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();


-- =====================================================
-- Table 23: Review Issues
-- Multiple issues can belong to one review
-- =====================================================

CREATE TABLE staypulse.review_issues (

    review_issue_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    review_id BIGINT NOT NULL
        REFERENCES staypulse.reviews(review_id)
        ON DELETE RESTRICT,

    issue_category_id INTEGER NOT NULL
        REFERENCES staypulse.issue_categories(issue_category_id)
        ON DELETE RESTRICT,

    issue_description TEXT NOT NULL,

    severity VARCHAR(20) NOT NULL
        CHECK (severity IN (
            'Low',
            'Medium',
            'High',
            'Critical'
        )),

    severity_weight SMALLINT
        GENERATED ALWAYS AS (
            CASE severity
                WHEN 'Low' THEN 1
                WHEN 'Medium' THEN 2
                WHEN 'High' THEN 3
                WHEN 'Critical' THEN 4
            END
        ) STORED,

    controllability VARCHAR(30) NOT NULL
        CHECK (controllability IN (
            'Controllable',
            'Partially Controllable',
            'Uncontrollable'
        )),

    responsible_department VARCHAR(100) NOT NULL,

    extraction_method VARCHAR(20) NOT NULL
        DEFAULT 'Manual'
        CHECK (extraction_method IN (
            'Manual',
            'Synthetic',
            'NLP'
        )),

    confidence_score NUMERIC(5,4)
        CHECK (confidence_score BETWEEN 0 AND 1),

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_review_issue
        UNIQUE (review_id, issue_category_id)

);

CREATE INDEX idx_review_issues_category
ON staypulse.review_issues(issue_category_id);


-- =====================================================
-- Table 24: Operations Cases
-- Guest complaint and resolution tracking
-- =====================================================

CREATE TABLE staypulse.operations_cases (

    case_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    case_reference VARCHAR(30) NOT NULL UNIQUE,

    booking_id BIGINT NOT NULL
        REFERENCES staypulse.bookings(booking_id)
        ON DELETE RESTRICT,

    issue_category_id INTEGER NOT NULL
        REFERENCES staypulse.issue_categories(issue_category_id)
        ON DELETE RESTRICT,

    review_issue_id BIGINT
        REFERENCES staypulse.review_issues(review_issue_id)
        ON DELETE RESTRICT,

    complaint_channel VARCHAR(50) NOT NULL,

    complaint_description TEXT NOT NULL,

    responsible_department VARCHAR(100) NOT NULL,

    severity VARCHAR(20) NOT NULL
        CHECK (severity IN (
            'Low',
            'Medium',
            'High',
            'Critical'
        )),

    controllability VARCHAR(30) NOT NULL
        CHECK (controllability IN (
            'Controllable',
            'Partially Controllable',
            'Uncontrollable'
        )),

    reported_at TIMESTAMPTZ NOT NULL,

    first_response_at TIMESTAMPTZ,

    resolved_at TIMESTAMPTZ,

    closed_at TIMESTAMPTZ,

    response_sla_minutes INTEGER NOT NULL
        CHECK (response_sla_minutes > 0),

    resolution_sla_minutes INTEGER NOT NULL
        CHECK (resolution_sla_minutes > 0),

    case_status VARCHAR(30) NOT NULL
        DEFAULT 'Open'
        CHECK (case_status IN (
            'Open',
            'In Progress',
            'Resolved',
            'Closed',
            'Reopened'
        )),

    resolution_summary TEXT,

    guest_recovery_attempted BOOLEAN NOT NULL
        DEFAULT FALSE,

    satisfaction_score SMALLINT
        CHECK (satisfaction_score BETWEEN 1 AND 5),

    reopen_count INTEGER NOT NULL DEFAULT 0
        CHECK (reopen_count >= 0),

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_case_response_time
        CHECK (
            first_response_at IS NULL
            OR first_response_at >= reported_at
        ),

    CONSTRAINT chk_case_resolution_time
        CHECK (
            resolved_at IS NULL
            OR (
                first_response_at IS NOT NULL
                AND resolved_at >= first_response_at
            )
        ),

    CONSTRAINT chk_case_closure_time
        CHECK (
            closed_at IS NULL
            OR (
                resolved_at IS NOT NULL
                AND closed_at >= resolved_at
            )
        ),

    CONSTRAINT chk_case_resolved_status
        CHECK (
            case_status NOT IN ('Resolved', 'Closed')
            OR resolved_at IS NOT NULL
        ),

    CONSTRAINT chk_case_closed_status
        CHECK (
            case_status <> 'Closed'
            OR closed_at IS NOT NULL
        )

);

CREATE INDEX idx_cases_booking
ON staypulse.operations_cases(booking_id);

CREATE INDEX idx_cases_reported
ON staypulse.operations_cases(reported_at);

CREATE INDEX idx_cases_status
ON staypulse.operations_cases(case_status);

CREATE INDEX idx_cases_category
ON staypulse.operations_cases(issue_category_id);

CREATE TRIGGER trg_operations_cases_updated_at
BEFORE UPDATE ON staypulse.operations_cases
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();


-- =====================================================
-- Table 25: Review Root Cause Analysis
-- =====================================================

CREATE TABLE staypulse.review_rca (

    rca_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    review_issue_id BIGINT NOT NULL UNIQUE
        REFERENCES staypulse.review_issues(review_issue_id)
        ON DELETE RESTRICT,

    internal_fact_check TEXT,

    why_1 TEXT,

    why_2 TEXT,

    why_3 TEXT,

    why_4 TEXT,

    why_5 TEXT,

    root_cause TEXT,

    guest_recovery_action TEXT,

    corrective_action TEXT,

    preventive_action TEXT,

    action_owner VARCHAR(100) NOT NULL,

    target_date DATE NOT NULL,

    rca_status VARCHAR(30) NOT NULL
        DEFAULT 'Pending'
        CHECK (rca_status IN (
            'Pending',
            'In Progress',
            'Submitted',
            'Closed'
        )),

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    submitted_at TIMESTAMPTZ,

    closed_at TIMESTAMPTZ,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_rca_submission
        CHECK (
            submitted_at IS NULL
            OR submitted_at >= created_at
        ),

    CONSTRAINT chk_rca_closure
        CHECK (
            closed_at IS NULL
            OR (
                submitted_at IS NOT NULL
                AND closed_at >= submitted_at
            )
        ),

    CONSTRAINT chk_rca_closed_status
        CHECK (
            rca_status <> 'Closed'
            OR (
                closed_at IS NOT NULL
                AND root_cause IS NOT NULL
                AND corrective_action IS NOT NULL
                AND preventive_action IS NOT NULL
            )
        )

);

CREATE INDEX idx_rca_status
ON staypulse.review_rca(rca_status);

CREATE INDEX idx_rca_target_date
ON staypulse.review_rca(target_date);

CREATE TRIGGER trg_review_rca_updated_at
BEFORE UPDATE ON staypulse.review_rca
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();

COMMIT;