-- =====================================================
-- Project: StayPulse
-- Module: Room Types Master Data
-- =====================================================

BEGIN;

INSERT INTO staypulse.room_types (
    room_type_code,
    room_type_name,
    standard_capacity,
    category_rank,
    description
)
VALUES
    ('STD', 'Standard Room', 2, 1,
     'Basic accommodation for two guests'),

    ('DLX', 'Deluxe Room', 2, 2,
     'Enhanced room with additional amenities'),

    ('SUP', 'Superior Room', 2, 3,
     'Premium room with upgraded facilities'),

    ('EXE', 'Executive Room', 2, 4,
     'Premium accommodation for business travellers'),

    ('FAM', 'Family Room', 4, 5,
     'Spacious accommodation for families'),

    ('JST', 'Junior Suite', 3, 6,
     'Suite with additional living space'),

    ('SUT', 'Suite', 4, 7,
     'Premium suite accommodation'),

    ('STU', 'Studio Apartment', 2, 3,
     'Studio accommodation with kitchenette'),

    ('1BR', 'One Bedroom Apartment', 3, 6,
     'Apartment with one separate bedroom'),

    ('2BR', 'Two Bedroom Apartment', 5, 8,
     'Apartment with two separate bedrooms'),

    ('3BR', 'Three Bedroom Apartment', 7, 9,
     'Apartment with three separate bedrooms'),

    ('PST', 'Presidential Suite', 4, 10,
     'Luxury suite with premium facilities')

ON CONFLICT (room_type_code) DO NOTHING;

COMMIT;