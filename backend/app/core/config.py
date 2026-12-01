
import os
from pathlib import Path

from dotenv import load_dotenv


# Project root directory.
# config.py -> core -> app -> backend -> nexus-bi
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Load environment variables from the project root .env file.
load_dotenv(PROJECT_ROOT / ".env")


# --------------------------------------------------
# DEVELOPMENT ORGANIZATION
# --------------------------------------------------

DEFAULT_ORGANIZATION_ID = "00000000-0000-4000-8000-000000000001"
DEFAULT_ORGANIZATION_NAME = "Nexus BI Development"


# --------------------------------------------------
# JWT AUTHENTICATION CONFIGURATION
# --------------------------------------------------

# Never hardcode a signing secret or provide an insecure fallback.
JWT_SECRET_KEY = os.getenv("NEXUS_BI_JWT_SECRET")

JWT_ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = 15

JWT_ISSUER = "nexus-bi"
JWT_AUDIENCE = "nexus-bi-api"


# --------------------------------------------------
# STORAGE CONFIGURATION
# --------------------------------------------------

_storage_setting = os.getenv("NEXUS_BI_STORAGE_DIR")

if _storage_setting:
    STORAGE_DIR = Path(_storage_setting).expanduser()

    if not STORAGE_DIR.is_absolute():
        STORAGE_DIR = PROJECT_ROOT / STORAGE_DIR
else:
    STORAGE_DIR = PROJECT_ROOT / "storage"


DATASETS_DIR = STORAGE_DIR / "datasets"

DATABASE_PATH = STORAGE_DIR / "nexus_bi.db"


def ensure_storage_directories() -> None:
    """Create required storage directories if they do not exist."""

    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
