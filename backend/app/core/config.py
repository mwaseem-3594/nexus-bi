
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import make_url


# --------------------------------------------------
# PROJECT CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]

load_dotenv(PROJECT_ROOT / ".env")

ENVIRONMENT = os.getenv(
    "NEXUS_BI_ENVIRONMENT",
    "development",
).strip().lower()


# --------------------------------------------------
# ORGANIZATION DEFAULTS
# --------------------------------------------------

DEFAULT_ORGANIZATION_ID = "00000000-0000-4000-8000-000000000001"
DEFAULT_ORGANIZATION_NAME = "Nexus BI Development"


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
    """Create the required storage directories."""

    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# DATABASE CONFIGURATION
# --------------------------------------------------

DATABASE_URL = os.getenv("NEXUS_BI_DATABASE_URL")

if not DATABASE_URL:
    DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"


# --------------------------------------------------
# JWT CONFIGURATION
# --------------------------------------------------

JWT_SECRET_KEY = os.getenv("NEXUS_BI_JWT_SECRET")

JWT_ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = 15
REFRESH_TOKEN_EXPIRE_DAYS = 30

JWT_ISSUER = "nexus-bi"
JWT_AUDIENCE = "nexus-bi-api"


# --------------------------------------------------
# AUTHENTICATION COOKIE CONFIGURATION
# --------------------------------------------------

def _get_boolean_setting(
    name: str,
    default: bool = False,
) -> bool:
    """Read and validate a boolean environment variable."""

    value = os.getenv(name)

    if value is None:
        return default

    normalized = value.strip().lower()

    if normalized in {"true", "1", "yes", "on"}:
        return True

    if normalized in {"false", "0", "no", "off"}:
        return False

    raise ValueError(
        f"{name} must be set to true or false."
    )


AUTH_COOKIE_SECURE = _get_boolean_setting(
    "NEXUS_BI_COOKIE_SECURE",
    default=False,
)

AUTH_COOKIE_SAMESITE = "lax"

REFRESH_COOKIE_NAME = "nexus_bi_refresh"
CSRF_COOKIE_NAME = "nexus_bi_csrf"

AUTH_COOKIE_PATH = "/api/v1/auth"


# --------------------------------------------------
# APPLICATION CONFIGURATION VALIDATION
# --------------------------------------------------

SUPPORTED_ENVIRONMENTS = {
    "development",
    "testing",
    "production",
}


def validate_application_configuration() -> None:
    """
    Validate application settings before the API starts.

    All environments require:
    - A valid JWT signing key.

    Production additionally requires:
    - PostgreSQL as the database.
    - Secure authentication cookies.
    """

    if ENVIRONMENT not in SUPPORTED_ENVIRONMENTS:
        raise ValueError(
            "NEXUS_BI_ENVIRONMENT must be "
            "'development', 'testing', or 'production'."
        )

    # Use the existing JWT validation logic.
    # Import locally to avoid a circular import:
    # tokens.py already imports configuration values.
    from backend.app.core.tokens import get_signing_key

    get_signing_key()

    if ENVIRONMENT == "production":

        database_backend = make_url(
            DATABASE_URL
        ).get_backend_name()

        if database_backend != "postgresql":
            raise ValueError(
                "Production requires PostgreSQL. "
                "SQLite is not supported in production."
            )

        if not AUTH_COOKIE_SECURE:
            raise ValueError(
                "Production requires "
                "NEXUS_BI_COOKIE_SECURE=true."
            )
