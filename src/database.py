
"""
StayPulse Database Connection Module

Provides centralized PostgreSQL connectivity
for the StayPulse platform.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text


# Locate the project root directory
BASE_DIR = Path(__file__).resolve().parents[1]

# Load environment variables
load_dotenv(BASE_DIR / ".env")

# Retrieve database connection URL
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is missing.")


# Configure SQLAlchemy to use Psycopg 3
DATABASE_URL = DATABASE_URL.replace(
    "postgresql://",
    "postgresql+psycopg://",
    1
)


# Create reusable database engine
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 15}
)


def test_connection():
    """Test PostgreSQL database connectivity."""

    try:
        with engine.connect() as connection:

            result = connection.execute(
                text("""
                    SELECT
                        current_database() AS database_name,
                        current_user AS connected_user,
                        version() AS postgres_version;
                """)
            )

            row = result.mappings().one()

            print("Database connection successful!")
            print("Database:", row["database_name"])
            print("User:", row["connected_user"])
            print("Version:", row["postgres_version"])

        return True

    except Exception as error:
        print("Database connection failed.")
        print("Error type:", type(error).__name__)
        return False


if __name__ == "__main__":
    raise SystemExit(0 if test_connection() else 1)
