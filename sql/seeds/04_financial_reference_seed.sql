-- StayPulse Financial Reference Data

BEGIN;

INSERT INTO staypulse.payment_types (
    payment_code,
    payment_name,
    payment_category
)
VALUES
    ('CASH', 'Cash', 'Offline'),
    ('CREDIT_CARD', 'Credit Card', 'Card'),
    ('DEBIT_CARD', 'Debit Card', 'Card'),
    ('BANK_TRANSFER', 'Bank Transfer', 'Banking'),
    ('PAYMENT_LINK', 'Online Payment Link', 'Online'),
    ('DIGITAL_WALLET', 'Digital Wallet', 'Online'),
    ('OTA_PREPAID', 'OTA Prepaid', 'OTA Collection'),
    ('CORPORATE_CREDIT', 'Corporate Credit Settlement', 'Credit'),
    ('TA_CREDIT', 'Travel Agent Credit Settlement', 'Credit')

ON CONFLICT (payment_code) DO NOTHING;


INSERT INTO staypulse.revenue_categories (
    category_code,
    category_name,
    revenue_group
)
VALUES
    ('BREAKFAST', 'Breakfast', 'Food and Beverage'),
    ('RESTAURANT', 'Restaurant', 'Food and Beverage'),
    ('ROOM_SERVICE', 'Room Service', 'Food and Beverage'),
    ('EARLY_CHECKIN', 'Early Check-in', 'Stay Services'),
    ('LATE_CHECKOUT', 'Late Check-out', 'Stay Services'),
    ('EXTRA_BED', 'Extra Bed', 'Stay Services'),
    ('ROOM_UPGRADE', 'Paid Room Upgrade', 'Stay Services'),
    ('LAUNDRY', 'Laundry', 'Guest Services'),
    ('TRANSPORT', 'Airport Transfer', 'Guest Services'),
    ('PARKING', 'Parking', 'Guest Services'),
    ('EVENTS', 'Events and Conference', 'Events'),
    ('CANCELLATION', 'Cancellation Charges', 'Booking Charges'),
    ('NO_SHOW', 'No-show Charges', 'Booking Charges'),
    ('OTHER', 'Other Revenue', 'Other')

ON CONFLICT (category_code) DO NOTHING;

COMMIT;
