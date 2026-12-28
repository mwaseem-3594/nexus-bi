
import ipaddress
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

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
# LOGGING CONFIGURATION
# --------------------------------------------------

LOG_LEVEL = os.getenv(
    "NEXUS_BI_LOG_LEVEL",
    "INFO",
).strip().upper()

SUPPORTED_LOG_LEVELS = {
    "DEBUG",
    "INFO",
    "WARNING",
    "ERROR",
    "CRITICAL",
}




# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

_CORS_ORIGINS_SETTING = os.getenv("NEXUS_BI_CORS_ORIGINS")

_CORS_ORIGINS_CONFIGURED = bool(
    _CORS_ORIGINS_SETTING and _CORS_ORIGINS_SETTING.strip()
)


def _parse_cors_origins(value: str | None) -> list[str]:
    """Parse and validate a comma-separated list of exact origins."""

    if value is None:
        return ["http://localhost:3000"]

    if not value.strip():
        return []

    origins = []

    for item in value.split(","):
        origin = item.strip()

        if (
            not origin
            or origin == "*"
            or any(character.isspace() for character in origin)
            or any(ord(character) < 32 or ord(character) == 127 for character in origin)
            or "?" in origin
            or "#" in origin
        ):
            raise ValueError(
                "NEXUS_BI_CORS_ORIGINS must contain exact, valid origins."
            )

        try:
            parsed = urlsplit(origin)
            hostname = parsed.hostname
            port = parsed.port
        except ValueError as exc:
            raise ValueError(
                "NEXUS_BI_CORS_ORIGINS contains an invalid origin."
            ) from exc

        if (
            parsed.scheme.lower() not in {"http", "https"}
            or not parsed.netloc
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
        ):
            raise ValueError(
                "NEXUS_BI_CORS_ORIGINS must contain valid origins "
                "without paths, credentials, queries, or fragments."
            )

        try:
            address = ipaddress.ip_address(hostname)
            normalized_hostname = str(address)
        except ValueError:
            if ":" in hostname or re.fullmatch(r"[0-9.]+", hostname):
                raise ValueError(
                    "NEXUS_BI_CORS_ORIGINS contains an invalid IP address."
                )

            try:
                ascii_hostname = hostname.encode("idna").decode("ascii").lower()
            except UnicodeError as exc:
                raise ValueError(
                    "NEXUS_BI_CORS_ORIGINS contains an invalid hostname."
                ) from exc

            has_trailing_dot = ascii_hostname.endswith(".")
            hostname_to_validate = (
                ascii_hostname[:-1] if has_trailing_dot else ascii_hostname
            )

            if (
                not hostname_to_validate
                or len(hostname_to_validate) > 253
                or any(
                    not label
                    or len(label) > 63
                    or re.fullmatch(
                        r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?",
                        label,
                    ) is None
                    for label in hostname_to_validate.split(".")
                )
            ):
                raise ValueError(
                    "NEXUS_BI_CORS_ORIGINS contains an invalid hostname."
                )

            normalized_hostname = ascii_hostname

        scheme = parsed.scheme.lower()

        # IPv6 addresses must remain enclosed in brackets in an origin.
        if ":" in normalized_hostname:
            normalized_hostname = f"[{normalized_hostname}]"

        default_port = 80 if scheme == "http" else 443

        if port is not None and port != default_port:
            normalized_hostname = f"{normalized_hostname}:{port}"

        if parsed.netloc.endswith(":"):
            raise ValueError(
                "NEXUS_BI_CORS_ORIGINS contains an invalid origin."
            )

        normalized_origin = f"{scheme}://{normalized_hostname}"

        if normalized_origin not in origins:
            origins.append(normalized_origin)

    return origins


CORS_ORIGINS = _parse_cors_origins(_CORS_ORIGINS_SETTING)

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

    if LOG_LEVEL not in SUPPORTED_LOG_LEVELS:
        raise ValueError(
            "NEXUS_BI_LOG_LEVEL must be one of: "
            "DEBUG, INFO, WARNING, ERROR, CRITICAL."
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

        if not _CORS_ORIGINS_CONFIGURED or not CORS_ORIGINS:
            raise ValueError(
                "Production requires an explicit "
                "NEXUS_BI_CORS_ORIGINS allowlist."
            )

        if any(
            not origin.startswith("https://")
            for origin in CORS_ORIGINS
        ):
            raise ValueError(
                "Production requires HTTPS origins in "
                "NEXUS_BI_CORS_ORIGINS."
            )
