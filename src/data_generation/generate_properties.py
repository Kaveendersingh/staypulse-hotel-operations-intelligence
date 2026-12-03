"""
StayPulse - Synthetic Property Data Generator

Generates:
1. Cities
2. Physical properties
3. Commercial property listings
4. Property room types

Uses existing PostgreSQL reference data.
Exports synthetic records into CSV files.
"""

import random
from datetime import timedelta

import pandas as pd
from sqlalchemy import create_engine
import os

from config import (
    RANDOM_SEED,
    DATASET_CONFIG,
    START_DATE,
    RAW_DATA_DIR
)


# Reproducibility
rng = random.Random(RANDOM_SEED)


# Database connection
database_url = os.environ["DATABASE_URL"]

if database_url.startswith("postgresql://"):
    database_url = database_url.replace(
        "postgresql://",
        "postgresql+psycopg://",
        1
    )

engine = create_engine(
    database_url,
    pool_pre_ping=True
)


# =====================================================
# 1. Load existing reference data
# =====================================================

def load_reference_data():

    with engine.connect() as connection:

        countries = pd.read_sql(
            """
            SELECT *
            FROM staypulse.countries
            WHERE is_active = TRUE
            ORDER BY country_code
            """,
            connection
        )

        hubs = pd.read_sql(
            """
            SELECT *
            FROM staypulse.hubs
            WHERE is_active = TRUE
            ORDER BY hub_code
            """,
            connection
        )

        room_types = pd.read_sql(
            """
            SELECT *
            FROM staypulse.room_types
            WHERE is_active = TRUE
            ORDER BY room_type_code
            """,
            connection
        )

    print("Reference data loaded:")
    print(f"Countries: {len(countries)}")
    print(f"Hubs: {len(hubs)}")
    print(f"Room Types: {len(room_types)}")

    return countries, hubs, room_types


# =====================================================
# 2. City master configuration
# =====================================================

CITY_MAPPING = [

    ("AE", "AE_DXB", "AE_DUB", "Dubai", "Asia/Dubai"),
    ("AE", "AE_AUH", "AE_ABD", "Abu Dhabi", "Asia/Dubai"),
    ("AE", "AE_NE", "AE_SHJ", "Sharjah", "Asia/Dubai"),

    ("SA", "SA_RYD", "SA_RYD", "Riyadh", "Asia/Riyadh"),
    ("SA", "SA_JED", "SA_JED", "Jeddah", "Asia/Riyadh"),
    ("SA", "SA_WEST", "SA_MAK", "Makkah", "Asia/Riyadh"),
    ("SA", "SA_EAST", "SA_DMM", "Dammam", "Asia/Riyadh"),

    ("BH", "BH_CENTRAL", "BH_MAN", "Manama", "Asia/Bahrain"),

    ("MY", "MY_CENTRAL", "MY_KUL", "Kuala Lumpur", "Asia/Kuala_Lumpur"),
    ("MY", "MY_NORTH", "MY_PEN", "George Town", "Asia/Kuala_Lumpur"),
    ("MY", "MY_SOUTH", "MY_MLK", "Melaka", "Asia/Kuala_Lumpur"),

    ("ID", "ID_JKT", "ID_JKT", "Jakarta", "Asia/Jakarta"),
    ("ID", "ID_JAVA", "ID_BDG", "Bandung", "Asia/Jakarta"),
    ("ID", "ID_BALI", "ID_DPS", "Denpasar", "Asia/Makassar"),
    ("ID", "ID_SUM", "ID_MDN", "Medan", "Asia/Jakarta"),

    ("TR", "TR_IST", "TR_IST", "Istanbul", "Europe/Istanbul"),
    ("TR", "TR_ANK", "TR_ANK", "Ankara", "Europe/Istanbul"),
    ("TR", "TR_ANT", "TR_ANT", "Antalya", "Europe/Istanbul")

]


# Illustrative nightly rates in local currencies

BASE_RATES = {
    "AE": (150, 450),
    "SA": (150, 500),
    "BH": (15, 50),
    "MY": (80, 300),
    "ID": (250000, 900000),
    "TR": (1500, 5000)
}


OPERATING_MODELS = [
    "Owned",
    "Fixed Lease",
    "Revenue Share",
    "Minimum Guarantee + Revenue Share",
    "Franchise",
    "Management Contract"
]


# =====================================================
# 3. Generate cities
# =====================================================

def generate_cities(countries, hubs):

    country_lookup = countries.set_index(
        "country_code"
    ).to_dict("index")

    hub_lookup = hubs.set_index(
        "hub_code"
    ).to_dict("index")

    records = []

    for country_code, hub_code, city_code, city_name, timezone in CITY_MAPPING:

        country_id = int(
            country_lookup[country_code]["country_id"]
        )

        hub_id = int(
            hub_lookup[hub_code]["hub_id"]
        )

        if int(hub_lookup[hub_code]["country_id"]) != country_id:
            raise ValueError(
                f"Invalid country-hub mapping: {hub_code}"
            )

        records.append({
            "country_id": country_id,
            "hub_id": hub_id,
            "city_code": city_code,
            "city_name": city_name,
            "timezone": timezone,
            "is_active": True
        })

    return pd.DataFrame(records)


# =====================================================
# 4. Generate physical hotels
# =====================================================

def generate_physical_properties(cities):

    records = []

    country_codes = sorted(BASE_RATES.keys())

    total_properties = DATASET_CONFIG[
        "physical_properties"
    ]

    if total_properties < len(country_codes):
        raise ValueError(
            "At least six properties are required."
        )

    for i in range(1, total_properties + 1):

        country_code = country_codes[
            (i - 1) % len(country_codes)
        ]

        eligible_cities = cities[
            cities["city_code"].str.startswith(
                country_code + "_"
            )
        ]

        city = rng.choice(
            eligible_cities.to_dict("records")
        )

        property_code = (
            f"SP_{city['city_code']}_{i:04d}"
        )

        property_name = (
            f"StayPulse Hotel {city['city_name']} {i:03d}"
        )

        contracted_rooms = rng.randint(30, 120)

        onboarding_date = START_DATE - timedelta(
            days=rng.randint(30, 730)
        )

        records.append({

            "physical_property_code": property_code,

            "city_code": city["city_code"],

            "property_name": property_name,

            "property_type": "Hotel",

            "star_rating": rng.choice([3, 4, 5]),

            "contracted_rooms": contracted_rooms,

            "total_floors": rng.randint(3, 12),

            "operating_model": rng.choice(
                OPERATING_MODELS
            ),

            "onboarding_date": onboarding_date,

            "standard_checkin_time": "14:00:00",

            "standard_checkout_time": "12:00:00",

            "smart_lock_enabled": rng.random() < 0.75,

            "is_active": True

        })

    return pd.DataFrame(records)


# =====================================================
# 5. Generate commercial listings
# =====================================================

def generate_listings(physical_properties):

    records = []

    dual_count = DATASET_CONFIG["dual_listings"]

    dual_properties = set(
        rng.sample(
            physical_properties[
                "physical_property_code"
            ].tolist(),
            dual_count
        )
    )

    for property_data in physical_properties.to_dict("records"):

        physical_code = property_data[
            "physical_property_code"
        ]

        records.append({

            "physical_property_code": physical_code,

            "property_code": f"{physical_code}_M",

            "property_name": property_data["property_name"],

            "brand_name": "StayPulse Hotels",

            "listing_type": "Main",

            "listing_start_date": property_data[
                "onboarding_date"
            ],

            "is_active": True

        })

        if physical_code in dual_properties:

            records.append({

                "physical_property_code": physical_code,

                "property_code": f"{physical_code}_D",

                "property_name": (
                    property_data["property_name"]
                    + " Collection"
                ),

                "brand_name": "StayPulse Collection",

                "listing_type": "Dual",

                "listing_start_date": property_data[
                    "onboarding_date"
                ],

                "is_active": True

            })

    return pd.DataFrame(records)


# =====================================================
# 6. Generate property room categories
# =====================================================

def generate_property_room_types(
    physical_properties,
    room_types
):

    records = []

    room_lookup = room_types.set_index(
        "room_type_code"
    ).to_dict("index")

    for property_data in physical_properties.to_dict("records"):

        total_rooms = property_data[
            "contracted_rooms"
        ]

        country_code = property_data[
            "city_code"
        ].split("_")[0]

        min_rate, max_rate = BASE_RATES[
            country_code
        ]

        standard_rooms = int(total_rooms * 0.60)

        deluxe_rooms = int(total_rooms * 0.30)

        suite_rooms = (
            total_rooms
            - standard_rooms
            - deluxe_rooms
        )

        room_distribution = [
            ("STD", standard_rooms, 1.0),
            ("DLX", deluxe_rooms, 1.3),
            ("SUT", suite_rooms, 1.8)
        ]

        base_rate = rng.randint(
            min_rate,
            max_rate
        )

        for room_code, room_count, multiplier in room_distribution:

            room = room_lookup[room_code]

            records.append({

                "physical_property_code": property_data[
                    "physical_property_code"
                ],

                "room_type_id": int(
                    room["room_type_id"]
                ),

                "total_rooms": room_count,

                "base_nightly_rate": round(
                    base_rate * multiplier,
                    2
                ),

                "max_occupancy": int(
                    room["standard_capacity"]
                ),

                "is_active": True

            })

    return pd.DataFrame(records)


# =====================================================
# 7. Basic data validation
# =====================================================

def validate_data(
    cities,
    physical_properties,
    listings,
    property_room_types
):

    assert cities["city_code"].is_unique

    assert physical_properties[
        "physical_property_code"
    ].is_unique

    assert listings["property_code"].is_unique

    assert len(physical_properties) == (
        DATASET_CONFIG["physical_properties"]
    )

    assert len(listings) == (
        DATASET_CONFIG["physical_properties"]
        + DATASET_CONFIG["dual_listings"]
    )

    expected_rooms = physical_properties.set_index(
        "physical_property_code"
    )["contracted_rooms"].sort_index()

    actual_rooms = property_room_types.groupby(
        "physical_property_code"
    )["total_rooms"].sum().sort_index()

    assert expected_rooms.equals(actual_rooms), (
        "Room inventory mismatch detected."
    )

    print("\nBasic data validation: PASSED")


# =====================================================
# 8. Export generated data
# =====================================================

def export_data(dataframes):

    print("\nExporting CSV files:")

    for filename, dataframe in dataframes.items():

        output_path = RAW_DATA_DIR / filename

        dataframe.to_csv(
            output_path,
            index=False,
            encoding="utf-8"
        )

        print(
            f"{filename}: {len(dataframe):,} records"
        )


# =====================================================
# 9. Main execution
# =====================================================

def main():

    print("=" * 55)
    print("StayPulse - Property Data Generator")
    print("=" * 55)

    countries, hubs, room_types = (
        load_reference_data()
    )

    cities = generate_cities(
        countries,
        hubs
    )

    physical_properties = (
        generate_physical_properties(cities)
    )

    listings = generate_listings(
        physical_properties
    )

    property_room_types = (
        generate_property_room_types(
            physical_properties,
            room_types
        )
    )

    validate_data(
        cities,
        physical_properties,
        listings,
        property_room_types
    )

    export_data({

        "cities.csv": cities,

        "physical_properties.csv": physical_properties,

        "properties.csv": listings,

        "property_room_types.csv": property_room_types

    })

    print("\nGeneration Summary")

    print(
        f"Physical Hotels: "
        f"{len(physical_properties)}"
    )

    print(
        f"Commercial Listings: "
        f"{len(listings)}"
    )

    print(
        f"Total Contracted Rooms: "
        f"{physical_properties['contracted_rooms'].sum()}"
    )

    print(
        f"Smart Lock Enabled Hotels: "
        f"{physical_properties['smart_lock_enabled'].sum()}"
    )

    print("\nProperty data generated successfully!")


if __name__ == "__main__":

    try:
        main()

    finally:
        engine.dispose()