
import os
from pathlib import Path


# Project root directory.
# config.py -> core -> app -> backend -> nexus-bi
PROJECT_ROOT = Path(__file__).resolve().parents[3]


# --------------------------------------------------
# DEVELOPMENT ORGANIZATION
# --------------------------------------------------

# Default organization for local development.
# Authentication will determine the organization in a future stage.
DEFAULT_ORGANIZATION_ID = "00000000-0000-4000-8000-000000000001"

DEFAULT_ORGANIZATION_NAME = "Nexus BI Development"


# --------------------------------------------------
# STORAGE CONFIGURATION
# --------------------------------------------------

# Can be overridden using the NEXUS_BI_STORAGE_DIR environment variable.
_storage_setting = os.getenv("NEXUS_BI_STORAGE_DIR")

if _storage_setting:
    STORAGE_DIR = Path(_storage_setting).expanduser()

    if not STORAGE_DIR.is_absolute():
        STORAGE_DIR = PROJECT_ROOT / STORAGE_DIR
else:
    STORAGE_DIR = PROJECT_ROOT / "storage"


# Permanent uploaded dataset directory.
DATASETS_DIR = STORAGE_DIR / "datasets"


# SQLite database location.
DATABASE_PATH = STORAGE_DIR / "nexus_bi.db"


def ensure_storage_directories() -> None:
    """
    Create required storage directories if they do not exist.
    """

    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
