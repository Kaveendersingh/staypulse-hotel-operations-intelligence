-- =====================================================
-- Project: StayPulse
-- Database Version: 1.1
-- Module 06: Payment Management
-- Scope: Resume-ready MVP
-- =====================================================

BEGIN;

-- =====================================================
-- Table 15: Payment Types
-- =====================================================

CREATE TABLE staypulse.payment_types (

    payment_type_id SMALLINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    payment_code VARCHAR(30) NOT NULL UNIQUE,

    payment_name VARCHAR(100) NOT NULL UNIQUE,

    payment_category VARCHAR(50) NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE

);


-- =====================================================
-- Table 16: Payment Transactions
-- =====================================================

CREATE TABLE staypulse.payments (

    payment_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    booking_id BIGINT NOT NULL,

    payment_type_id SMALLINT NOT NULL,

    transaction_reference VARCHAR(100)
        NOT NULL UNIQUE,

    transaction_type VARCHAR(20) NOT NULL,

    transaction_status VARCHAR(20) NOT NULL,

    parent_payment_id BIGINT,

    amount NUMERIC(14,2) NOT NULL,

    currency_code CHAR(3) NOT NULL,

    transaction_at TIMESTAMPTZ NOT NULL,

    remarks TEXT,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_payment_booking
        FOREIGN KEY (booking_id)
        REFERENCES staypulse.bookings(booking_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_payment_type
        FOREIGN KEY (payment_type_id)
        REFERENCES staypulse.payment_types(
            payment_type_id
        )
        ON DELETE RESTRICT,

    CONSTRAINT fk_parent_payment
        FOREIGN KEY (parent_payment_id)
        REFERENCES staypulse.payments(payment_id)
        ON DELETE RESTRICT,

    CONSTRAINT chk_transaction_type
        CHECK (transaction_type IN (
            'Payment',
            'Refund',
            'Chargeback'
        )),

    CONSTRAINT chk_transaction_status
        CHECK (transaction_status IN (
            'Pending',
            'Successful',
            'Failed',
            'Cancelled'
        )),

    CONSTRAINT chk_payment_amount
        CHECK (amount > 0),

    CONSTRAINT chk_payment_currency
        CHECK (currency_code ~ '^[A-Z]{3}$'),

    CONSTRAINT chk_payment_parent
        CHECK (
            (
                transaction_type = 'Payment'
                AND parent_payment_id IS NULL
            )
            OR
            (
                transaction_type IN (
                    'Refund',
                    'Chargeback'
                )
                AND parent_payment_id IS NOT NULL
                AND parent_payment_id <> payment_id
            )
        )

);

CREATE INDEX idx_payments_booking
ON staypulse.payments(booking_id);

CREATE INDEX idx_payments_transaction_at
ON staypulse.payments(transaction_at);

CREATE INDEX idx_payments_status
ON staypulse.payments(transaction_status);

CREATE INDEX idx_payments_parent
ON staypulse.payments(parent_payment_id);

CREATE TRIGGER trg_payments_updated_at
BEFORE UPDATE ON staypulse.payments
FOR EACH ROW
EXECUTE FUNCTION staypulse.set_updated_at();

COMMENT ON TABLE staypulse.payments IS
'Booking-level payment, refund and chargeback transactions';

COMMIT;