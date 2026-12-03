-- StayPulse Guest Experience Reference Data

BEGIN;

INSERT INTO staypulse.review_sources (
    source_code,
    source_name,
    max_rating
)
VALUES
    ('BDC', 'Booking.com', 10),
    ('AGODA', 'Agoda', 10),
    ('GMB', 'Google Reviews', 5),
    ('EXPEDIA', 'Expedia', 10),
    ('DIRECT', 'Direct Guest Feedback', 10)

ON CONFLICT (source_code) DO NOTHING;


INSERT INTO staypulse.issue_categories (
    l1_category,
    l2_category,
    default_department
)
VALUES
    ('Booking Issues', 'Booking Details', 'Front Office'),
    ('Booking Issues', 'Tech/Sync Issue', 'IT'),
    ('Booking Issues', 'Overbooking', 'Revenue'),

    ('Check-in Problems', 'Check-in Denied', 'Front Office'),
    ('Check-in Problems', 'Check-in Delay', 'Front Office'),
    ('Check-in Problems', 'Extra Charge Asked', 'Front Office'),

    ('Communication Gap', 'Unresponsive Staff', 'Front Office'),
    ('Communication Gap', 'Language Barrier', 'Front Office'),

    ('Incorrect Info', 'Hotel Related Information', 'Revenue'),
    ('Incorrect Info', 'Room Category Information', 'Revenue'),

    ('Missing Amenities', 'Toiletries Missing', 'Housekeeping'),
    ('Missing Amenities', 'Towels Missing', 'Housekeeping'),
    ('Missing Amenities', 'Wi-Fi Unavailable', 'IT'),

    ('Poor & Slow Service', 'Delayed Housekeeping', 'Housekeeping'),
    ('Poor & Slow Service', 'Delayed Room Service', 'Food and Beverage'),

    ('Property Issue', 'Elevator Not Working', 'Engineering'),
    ('Property Issue', 'Parking Issue', 'Security'),
    ('Property Issue', 'Noise Disturbance', 'Security'),

    ('Refund Delay', 'Refund Processing Delay', 'Finance'),
    ('Refund Delay', 'Refund Approval Pending', 'Management'),

    ('Room Condition', 'Room Cleanliness', 'Housekeeping'),
    ('Room Condition', 'Unpleasant Smell', 'Housekeeping'),
    ('Room Condition', 'Old Furniture', 'Engineering'),
    ('Room Condition', 'AC Not Working', 'Engineering'),
    ('Room Condition', 'Plumbing Issue', 'Engineering'),
    ('Room Condition', 'Pest Issue', 'Housekeeping'),

    ('Service Issue', 'Breakfast Quality', 'Food and Beverage'),
    ('Service Issue', 'Hot Water Unavailable', 'Engineering'),
    ('Service Issue', 'Smart Lock Failure', 'IT'),

    ('Staff Behaviour', 'Rude Staff', 'Front Office'),
    ('Staff Behaviour', 'Unprofessional Behaviour', 'Management')

ON CONFLICT (l1_category, l2_category) DO NOTHING;

COMMIT;