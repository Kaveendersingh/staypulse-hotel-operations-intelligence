-- StayPulse Communication Reference Data

BEGIN;

INSERT INTO staypulse.communication_channels (
    channel_code,
    channel_name,
    supports_automation
)
VALUES
    ('WHATSAPP', 'WhatsApp', TRUE),
    ('SMS', 'SMS', TRUE),
    ('EMAIL', 'Email', TRUE),
    ('OTA', 'OTA Messaging', TRUE),
    ('CALL', 'Direct Call', FALSE)

ON CONFLICT (channel_code) DO NOTHING;


INSERT INTO staypulse.communication_templates (
    template_code,
    template_name,
    trigger_event,
    journey_stage,
    template_body
)
VALUES
    (
        'BOOKING_CONFIRMATION',
        'Booking Confirmation',
        'Booking Confirmed',
        'Booking',
        'Your booking has been confirmed.'
    ),
    (
        'PRECHECKIN_LINK',
        'Digital Pre-check-in Link',
        '48 Hours Before Check-in or Last-minute Booking',
        'Pre-arrival',
        'Please complete your digital pre-check-in.'
    ),
    (
        'PRECHECKIN_REMINDER',
        'Pre-check-in Reminder',
        '24 Hours Before Check-in if Incomplete',
        'Pre-arrival',
        'Please complete your pending pre-check-in.'
    ),
    (
        'ARRIVAL_INSTRUCTIONS',
        'Arrival Instructions',
        'Arrival Day',
        'Arrival',
        'Please review your hotel arrival instructions.'
    ),
    (
        'ACCESS_CODE',
        'Room Access Instructions',
        '2 Hours Before Check-in if Eligible',
        'Arrival',
        'Your secure room access instructions are ready.'
    ),
    (
        'WELCOME_MESSAGE',
        'Welcome Message',
        'Guest Checked In',
        'During Stay',
        'Welcome! We hope you enjoy your stay.'
    ),
    (
        'STAY_FEEDBACK',
        'During Stay Feedback',
        'During Guest Stay',
        'During Stay',
        'How is your stay going? Let us know if you need assistance.'
    ),
    (
        'CHECKOUT_REMINDER',
        'Check-out Reminder',
        'Before Scheduled Check-out',
        'Departure',
        'This is a reminder of your scheduled check-out.'
    ),
    (
        'REVIEW_REQUEST',
        'Review Request',
        'Guest Checked Out',
        'Post-stay',
        'Thank you for staying with us. Please share your feedback.'
    ),
    (
        'REVIEW_REMINDER_24H',
        'First Review Reminder',
        '24 Hours After Check-out if No Review',
        'Post-stay',
        'We would appreciate your feedback about your stay.'
    ),
    (
        'REVIEW_REMINDER_48H',
        'Final Review Reminder',
        '48 Hours After Check-out if No Review',
        'Post-stay',
        'Please share your experience with us.'
    )

ON CONFLICT (template_code) DO NOTHING;

COMMIT;