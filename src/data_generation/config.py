"""
StayPulse - Synthetic Data Generation Configuration

Controls dataset size, reproducibility,
historical period and output directories.
"""

import os
from pathlib import Path
from datetime import date, timedelta
from dotenv import load_dotenv


# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Load environment variables
load_dotenv(PROJECT_ROOT / ".env")

# Reproducibility
RANDOM_SEED = int(os.getenv("RANDOM_SEED", "42"))

# Dataset generation mode
DATASET_MODE = "small"

# Fixed historical period for reproducibility
END_DATE = date(2026, 11, 30)
START_DATE = END_DATE - timedelta(days=364)

# Dataset size configuration
DATASET_PROFILES = {

    "small": {
        "physical_properties": 12,
        "dual_listings": 3,
        "guests": 1000,
        "bookings": 2000
    },

    "medium": {
        "physical_properties": 30,
        "dual_listings": 6,
        "guests": 10000,
        "bookings": 20000
    },

    "large": {
        "physical_properties": 100,
        "dual_listings": 20,
        "guests": 60000,
        "bookings": 100000
    }

}

DATASET_CONFIG = DATASET_PROFILES[DATASET_MODE]

# Country distribution weights
COUNTRY_WEIGHTS = {
    "AE": 0.30,
    "SA": 0.25,
    "BH": 0.10,
    "MY": 0.15,
    "ID": 0.10,
    "TR": 0.10
}

# Output directories
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
SAMPLE_DATA_DIR = PROJECT_ROOT / "data" / "sample"

# Create directories if they do not exist
for directory in [
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
    SAMPLE_DATA_DIR
]:
    directory.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":

    print("=" * 50)
    print("StayPulse Data Generation Configuration")
    print("=" * 50)

    print(f"Dataset Mode: {DATASET_MODE}")
    print(f"Random Seed: {RANDOM_SEED}")
    print(f"Start Date: {START_DATE}")
    print(f"End Date: {END_DATE}")

    print(
        f"Historical Days: "
        f"{(END_DATE - START_DATE).days + 1}"
    )

    print("\nDataset Targets:")

    for key, value in DATASET_CONFIG.items():
        print(f"{key}: {value:,}")

    print("\nConfiguration loaded successfully!")