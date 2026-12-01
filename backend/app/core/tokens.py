
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from jwt.exceptions import InvalidTokenError

from backend.app.core.config import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    JWT_ALGORITHM,
    JWT_AUDIENCE,
    JWT_ISSUER,
    JWT_SECRET_KEY,
)


class TokenConfigurationError(RuntimeError):
    """Raised when JWT configuration is missing or insecure."""


class TokenValidationError(ValueError):
    """Raised when an access token is invalid or expired."""


def get_signing_key() -> str:
    """Return the configured JWT secret after validating its strength."""

    if not JWT_SECRET_KEY:
        raise TokenConfigurationError(
            "NEXUS_BI_JWT_SECRET is not configured."
        )

    if len(JWT_SECRET_KEY.encode("utf-8")) < 32:
        raise TokenConfigurationError(
            "The JWT secret must contain at least 32 bytes."
        )

    return JWT_SECRET_KEY


def create_access_token(
    subject: str,
    expires_delta: timedelta | None = None,
) -> str:
    """
    Create a signed JWT access token.

    The subject is the authenticated user's UUID.
    """

    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("Token subject must be a non-empty string.")

    signing_key = get_signing_key()

    now = datetime.now(timezone.utc)

    if expires_delta is None:
        expires_delta = timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        )

    if expires_delta.total_seconds() <= 0:
        raise ValueError("Token lifetime must be positive.")

    expires_at = now + expires_delta

    payload = {
        "sub": subject,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now,
        "exp": expires_at,
        "jti": str(uuid4()),
    }

    return jwt.encode(
        payload,
        signing_key,
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> dict:
    """
    Verify a JWT and return its claims.

    Invalid, expired, or incorrectly signed tokens are rejected.
    """

    if not isinstance(token, str) or not token:
        raise TokenValidationError("Invalid access token.")

    signing_key = get_signing_key()

    try:
        payload = jwt.decode(
            token,
            signing_key,
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
            options={
                "require": [
                    "sub",
                    "iss",
                    "aud",
                    "iat",
                    "exp",
                    "jti",
                ]
            },
        )

        return payload

    except InvalidTokenError as exc:
        raise TokenValidationError(
            "Invalid or expired access token."
        ) from exc
