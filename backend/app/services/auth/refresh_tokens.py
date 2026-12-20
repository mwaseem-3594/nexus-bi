
import hashlib
import secrets

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from backend.app.core.config import REFRESH_TOKEN_EXPIRE_DAYS
from backend.app.models import RefreshSession


# --------------------------------------------------
# REFRESH TOKEN CONFIGURATION
# --------------------------------------------------

class RefreshTokenError(Exception):
    """Base exception for refresh-token errors."""


class InvalidRefreshTokenError(RefreshTokenError):
    """Raised when a refresh token is invalid or expired."""


class RefreshTokenReuseError(RefreshTokenError):
    """Raised when an already-used refresh token is presented again."""


# --------------------------------------------------
# TOKEN GENERATION AND HASHING
# --------------------------------------------------

def generate_refresh_token() -> str:
    """
    Generate a cryptographically secure random refresh token.

    The raw token is returned only to the caller.
    Never store it directly in the database.
    """

    return secrets.token_urlsafe(64)


def hash_refresh_token(token: str) -> str:
    """
    Create a SHA-256 hash of a refresh token.

    Only this hash is stored in the database.
    """

    if not isinstance(token, str) or not token:
        raise ValueError("Refresh token must be a non-empty string.")

    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# --------------------------------------------------
# DATETIME HELPERS
# --------------------------------------------------

def _utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""

    return datetime.now(timezone.utc)


def _ensure_utc(value: datetime) -> datetime:
    """
    Normalize a datetime to UTC.

    SQLite may return timezone-naive datetime values
    even when timezone=True is configured.
    """

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


# --------------------------------------------------
# INTERNAL SESSION HELPERS
# --------------------------------------------------

def _revoke_family(
    db: Session,
    family_id: str,
) -> None:
    """Revoke every active session belonging to a token family."""

    now = _utc_now()

    sessions = (
        db.query(RefreshSession)
        .filter(
            RefreshSession.family_id == family_id,
            RefreshSession.revoked_at.is_(None),
        )
        .all()
    )

    for session in sessions:
        session.revoked_at = now


def _create_session_record(
    db: Session,
    user_id: str,
    family_id: str,
    raw_token: str,
) -> None:
    """Create a database record for a refresh token."""

    session = RefreshSession(
        user_id=user_id,
        family_id=family_id,
        token_hash=hash_refresh_token(raw_token),
        expires_at=(
            _utc_now()
            + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
        ),
    )

    db.add(session)


def _commit_with_rollback(db: Session) -> None:
    """
    Commit the current transaction.

    If the commit fails, roll back the transaction
    and re-raise the original exception.
    """

    try:
        db.commit()

    except Exception:
        db.rollback()
        raise


# --------------------------------------------------
# CREATE REFRESH SESSION
# --------------------------------------------------

def create_refresh_session(
    db: Session,
    user_id: str,
) -> str:
    """
    Create the first refresh token for a user.

    A new token family is created for each login.
    Returns the raw token to be placed in an HttpOnly cookie.
    """

    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("A valid user ID is required.")

    raw_token = generate_refresh_token()
    family_id = str(uuid4())

    _create_session_record(
        db=db,
        user_id=user_id,
        family_id=family_id,
        raw_token=raw_token,
    )

    _commit_with_rollback(db)

    return raw_token


# --------------------------------------------------
# ROTATE REFRESH TOKEN
# --------------------------------------------------

def rotate_refresh_token(
    db: Session,
    raw_token: str,
) -> tuple[str, str]:
    """
    Atomically validate and rotate a refresh token.

    Only one request can successfully claim an active token.
    Reuse of a revoked token revokes the entire token family.
    """

    if not isinstance(raw_token, str) or not raw_token:
        raise InvalidRefreshTokenError("Invalid refresh token.")

    token_hash = hash_refresh_token(raw_token)
    now = _utc_now()

    # Find the original session.
    session = (
        db.query(RefreshSession)
        .filter(RefreshSession.token_hash == token_hash)
        .first()
    )

    if session is None:
        raise InvalidRefreshTokenError("Invalid refresh token.")

    user_id = session.user_id
    family_id = session.family_id

    # Atomically claim the token.
    # Only an active, unexpired token can be claimed.
    claimed_rows = (
        db.query(RefreshSession)
        .filter(
            RefreshSession.token_hash == token_hash,
            RefreshSession.revoked_at.is_(None),
            RefreshSession.expires_at > now,
        )
        .update(
            {RefreshSession.revoked_at: now},
            synchronize_session=False,
        )
    )

    # Another request already claimed this token,
    # or the token has expired.
    if claimed_rows != 1:

        db.rollback()

        # Reload the latest database state.
        session = (
            db.query(RefreshSession)
            .filter(RefreshSession.token_hash == token_hash)
            .first()
        )

        if session is None:
            raise InvalidRefreshTokenError("Invalid refresh token.")

        if session.revoked_at is not None:
            _revoke_family(db, family_id)
            _commit_with_rollback(db)

            raise RefreshTokenReuseError(
                "Refresh token reuse detected. Please log in again."
            )

        if _ensure_utc(session.expires_at) <= now:
            _revoke_family(db, family_id)
            _commit_with_rollback(db)

            raise InvalidRefreshTokenError(
                "Refresh token has expired."
            )

        raise InvalidRefreshTokenError(
            "Refresh token could not be rotated."
        )

    try:
        # Create exactly one replacement after claiming the old token.
        new_raw_token = generate_refresh_token()

        _create_session_record(
            db=db,
            user_id=user_id,
            family_id=family_id,
            raw_token=new_raw_token,
        )

        # Old-token revocation and replacement creation
        # are committed in the same transaction.
        db.commit()

    except Exception:
        db.rollback()
        raise

    return new_raw_token, user_id


# --------------------------------------------------
# REVOKE TOKEN FAMILY
# --------------------------------------------------

def revoke_token_family(
    db: Session,
    family_id: str,
) -> None:
    """Revoke all active refresh tokens in a token family."""

    _revoke_family(db, family_id)
    _commit_with_rollback(db)


# --------------------------------------------------
# LOGOUT: REVOKE PRESENTED REFRESH TOKEN
# --------------------------------------------------

def revoke_refresh_token(
    db: Session,
    raw_token: str,
) -> None:
    """
    Revoke the entire token family associated with a refresh token.

    Used during logout.
    """

    if not isinstance(raw_token, str) or not raw_token:
        return

    token_hash = hash_refresh_token(raw_token)

    session = (
        db.query(RefreshSession)
        .filter(RefreshSession.token_hash == token_hash)
        .first()
    )

    if session is None:
        return

    _revoke_family(db, session.family_id)
    _commit_with_rollback(db)


# --------------------------------------------------
# REVOKE ALL USER SESSIONS
# --------------------------------------------------

def revoke_user_sessions(
    db: Session,
    user_id: str,
) -> None:
    """Revoke every active refresh session belonging to a user."""

    now = _utc_now()

    sessions = (
        db.query(RefreshSession)
        .filter(
            RefreshSession.user_id == user_id,
            RefreshSession.revoked_at.is_(None),
        )
        .all()
    )

    for session in sessions:
        session.revoked_at = now

    _commit_with_rollback(db)
