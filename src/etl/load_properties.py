"""
StayPulse - Property ETL Pipeline

Extracts synthetic CSV files, transforms business
codes into database IDs, and loads property data
into PostgreSQL using a single transaction.
"""

import os
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text

# =====================================================
# 1. Import project configuration
# =====================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(PROJECT_ROOT))

from src.data_generation.config import (
    RAW_DATA_DIR,
    DATASET_CONFIG
)

# =====================================================
# 2. Database connection
# =====================================================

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
# 3. Extract CSV files
# =====================================================

def extract_data():

    datasets = {}

    filenames = [
        "cities",
        "physical_properties",
        "properties",
        "property_room_types"
    ]

    print("\nEXTRACT PHASE")

    for filename in filenames:

        file_path = RAW_DATA_DIR / f"{filename}.csv"

        if not file_path.exists():

            raise FileNotFoundError(
                f"Missing file: {file_path}"
            )

        dataframe = pd.read_csv(file_path)

        datasets[filename] = dataframe

        print(
            f"{filename}: "
            f"{len(dataframe):,} records extracted"
        )

    return datasets

# =====================================================
# 4. Validate extracted data
# =====================================================

def validate_data(datasets):

    print("\nVALIDATION PHASE")

    for name, dataframe in datasets.items():

        if dataframe.empty:

            raise ValueError(
                f"{name} contains no records."
            )

        if dataframe.isnull().any().any():

            raise ValueError(
                f"{name} contains missing values."
            )

        if dataframe.duplicated().any():

            raise ValueError(
                f"{name} contains duplicate records."
            )

    physical = datasets["physical_properties"]

    room_types = datasets["property_room_types"]

    expected_rooms = physical.set_index(
        "physical_property_code"
    )["contracted_rooms"].sort_index()

    actual_rooms = room_types.groupby(
        "physical_property_code"
    )["total_rooms"].sum().sort_index()

    if not expected_rooms.equals(actual_rooms):

        raise ValueError(
            "Contracted room reconciliation failed."
        )

    if len(physical) != DATASET_CONFIG["physical_properties"]:

        raise ValueError(
            "Unexpected physical property count."
        )

    print("Missing value validation: PASSED")
    print("Duplicate validation: PASSED")
    print("Room inventory reconciliation: PASSED")

# =====================================================
# 5. Generic PostgreSQL upsert function
# =====================================================

def upsert_dataframe(
    connection,
    dataframe,
    table_name,
    conflict_columns
):

    columns = dataframe.columns.tolist()

    column_names = ", ".join(columns)

    placeholders = ", ".join(
        f":{column}" for column in columns
    )

    conflict_target = ", ".join(
        conflict_columns
    )

    update_columns = [

        column for column in columns

        if column not in conflict_columns

    ]

    update_clause = ", ".join(

        f"{column} = EXCLUDED.{column}"

        for column in update_columns

    )

    query = text(f"""
        INSERT INTO staypulse.{table_name}
        ({column_names})

        VALUES ({placeholders})

        ON CONFLICT ({conflict_target})

        DO UPDATE SET {update_clause}
    """)

    records = dataframe.to_dict(
        orient="records"
    )

    connection.execute(
        query,
        records
    )

    print(
        f"{table_name}: "
        f"{len(records):,} records processed"
    )

# =====================================================
# 6. Resolve business codes into database IDs
# =====================================================

def map_database_ids(
    dataframe,
    source_column,
    target_column,
    lookup
):

    dataframe = dataframe.copy()

    dataframe[target_column] = (
        dataframe[source_column].map(lookup)
    )

    if dataframe[target_column].isnull().any():

        missing_codes = dataframe.loc[
            dataframe[target_column].isnull(),
            source_column
        ].unique()

        raise ValueError(
            f"Unmapped codes: {missing_codes}"
        )

    dataframe[target_column] = (
        dataframe[target_column].astype(int)
    )

    dataframe = dataframe.drop(
        columns=[source_column]
    )

    return dataframe

# =====================================================
# 7. Transform and load
# =====================================================

def transform_and_load(datasets):

    print("\nTRANSFORM AND LOAD PHASE")

    with engine.begin() as connection:

        # ---------------------------------------------
        # Load cities
        # ---------------------------------------------

        cities = datasets["cities"].copy()

        upsert_dataframe(
            connection,
            cities,
            "cities",
            ["city_code"]
        )

        # Fetch actual city IDs from PostgreSQL

        city_master = pd.read_sql(
            """
            SELECT city_id, city_code
            FROM staypulse.cities
            """,
            connection
        )

        city_lookup = dict(
            zip(
                city_master["city_code"],
                city_master["city_id"]
            )
        )

        # ---------------------------------------------
        # Transform physical properties
        # ---------------------------------------------

        physical = map_database_ids(
            datasets["physical_properties"],
            "city_code",
            "city_id",
            city_lookup
        )

        physical["onboarding_date"] = (
            pd.to_datetime(
                physical["onboarding_date"]
            ).dt.date
        )

        for column in [
            "standard_checkin_time",
            "standard_checkout_time"
        ]:

            physical[column] = pd.to_datetime(
                physical[column],
                format="%H:%M:%S"
            ).dt.time

        upsert_dataframe(
            connection,
            physical,
            "physical_properties",
            ["physical_property_code"]
        )

        # Fetch actual physical property IDs

        physical_master = pd.read_sql(
            """
            SELECT
                physical_property_id,
                physical_property_code
            FROM staypulse.physical_properties
            """,
            connection
        )

        physical_lookup = dict(
            zip(
                physical_master[
                    "physical_property_code"
                ],
                physical_master[
                    "physical_property_id"
                ]
            )
        )

        # ---------------------------------------------
        # Transform commercial listings
        # ---------------------------------------------

        listings = map_database_ids(
            datasets["properties"],
            "physical_property_code",
            "physical_property_id",
            physical_lookup
        )

        listings["listing_start_date"] = (
            pd.to_datetime(
                listings["listing_start_date"]
            ).dt.date
        )

        upsert_dataframe(
            connection,
            listings,
            "properties",
            ["property_code"]
        )

        # ---------------------------------------------
        # Transform property room types
        # ---------------------------------------------

        room_types = map_database_ids(
            datasets["property_room_types"],
            "physical_property_code",
            "physical_property_id",
            physical_lookup
        )

        upsert_dataframe(
            connection,
            room_types,
            "property_room_types",
            [
                "physical_property_id",
                "room_type_id"
            ]
        )

        # ---------------------------------------------
        # Database reconciliation
        # ---------------------------------------------

        mismatches = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM (
                    SELECT
                        p.physical_property_id

                    FROM staypulse.physical_properties p

                    LEFT JOIN staypulse.property_room_types r
                        ON p.physical_property_id =
                           r.physical_property_id

                    GROUP BY
                        p.physical_property_id,
                        p.contracted_rooms

                    HAVING p.contracted_rooms <>
                        COALESCE(SUM(r.total_rooms), 0)
                ) AS invalid_properties
            """)
        ).scalar_one()

        if mismatches != 0:

            raise ValueError(
                "Database inventory reconciliation failed."
            )

        print("\nDatabase reconciliation: PASSED")

    print("Database transaction committed successfully!")

# =====================================================
# 8. Final database summary
# =====================================================

def print_summary():

    with engine.connect() as connection:

        print("\nFINAL DATABASE SUMMARY")

        for table in [
            "cities",
            "physical_properties",
            "properties",
            "property_room_types"
        ]:

            count = connection.execute(
                text(
                    f"SELECT COUNT(*) "
                    f"FROM staypulse.{table}"
                )
            ).scalar_one()

            print(f"{table}: {count:,}")

        total_rooms = connection.execute(
            text("""
                SELECT SUM(contracted_rooms)
                FROM staypulse.physical_properties
            """)
        ).scalar_one()

        print(f"Total Contracted Rooms: {total_rooms:,}")

# =====================================================
# 9. Main execution
# =====================================================

def main():

    print("=" * 55)
    print("StayPulse - Property ETL Pipeline")
    print("=" * 55)

    datasets = extract_data()

    validate_data(datasets)

    transform_and_load(datasets)

    print_summary()

    print("\nProperty ETL completed successfully!")

if __name__ == "__main__":

    try:

        main()

    finally:

        engine.dispose()