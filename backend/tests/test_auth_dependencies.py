
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from backend.app.core import tokens
from backend.app.core.dependencies import get_current_user
from backend.app.core.security import hash_password
from backend.app.models import User


TEST_EMAIL = "dependency@nexusbi.test"
TEST_PASSWORD = "NexusBI-Dependency-Test-Password"


@pytest.fixture(autouse=True)
def test_jwt_secret(monkeypatch):
    """Use a test-only JWT signing secret."""

    monkeypatch.setattr(
        tokens,
        "JWT_SECRET_KEY",
        "nexus-bi-test-secret-that-is-at-least-32-bytes",
    )


def create_test_user(client, is_active=True):
    """Create a user in the temporary test database."""

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        user = User(
            email=TEST_EMAIL,
            password_hash=hash_password(TEST_PASSWORD),
            is_active=is_active,
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        return user.user_id


def create_credentials(user_id):
    """Create Bearer credentials containing a valid access token."""

    access_token = tokens.create_access_token(
        subject=user_id
    )

    return HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=access_token,
    )


def create_expired_credentials(user_id):
    """Create a correctly signed but expired JWT."""

    now = datetime.now(timezone.utc)

    payload = {
        "sub": user_id,
        "iss": tokens.JWT_ISSUER,
        "aud": tokens.JWT_AUDIENCE,
        "iat": now - timedelta(minutes=2),
        "exp": now - timedelta(minutes=1),
        "jti": str(uuid4()),
    }

    expired_token = jwt.encode(
        payload,
        tokens.get_signing_key(),
        algorithm=tokens.JWT_ALGORITHM,
    )

    return HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=expired_token,
    )


# --------------------------------------------------
# AUTHENTICATION DEPENDENCY TESTS
# --------------------------------------------------

def test_missing_token_is_rejected(client):
    """A request without credentials must receive HTTP 401."""

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        with pytest.raises(HTTPException) as error:
            get_current_user(
                credentials=None,
                db=db,
            )

    assert error.value.status_code == 401
    assert error.value.detail == "Authentication required."


def test_invalid_token_is_rejected(client):
    """An invalid JWT must receive HTTP 401."""

    session_factory = client.app.state.test_session_local

    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials="invalid.jwt.token",
    )

    with session_factory() as db:
        with pytest.raises(HTTPException) as error:
            get_current_user(
                credentials=credentials,
                db=db,
            )

    assert error.value.status_code == 401
    assert error.value.detail == "Invalid or expired access token."


def test_expired_token_is_rejected(client):
    """An expired JWT must receive HTTP 401."""

    user_id = create_test_user(client)

    credentials = create_expired_credentials(user_id)

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        with pytest.raises(HTTPException) as error:
            get_current_user(
                credentials=credentials,
                db=db,
            )

    assert error.value.status_code == 401
    assert error.value.detail == "Invalid or expired access token."


def test_valid_token_returns_active_user(client):
    """A valid token for an active user must return that user."""

    user_id = create_test_user(client)

    credentials = create_credentials(user_id)

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        authenticated_user = get_current_user(
            credentials=credentials,
            db=db,
        )

        assert authenticated_user.user_id == user_id
        assert authenticated_user.email == TEST_EMAIL
        assert authenticated_user.is_active is True


def test_inactive_user_is_rejected(client):
    """An inactive user must not access protected endpoints."""

    user_id = create_test_user(
        client,
        is_active=False,
    )

    credentials = create_credentials(user_id)

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        with pytest.raises(HTTPException) as error:
            get_current_user(
                credentials=credentials,
                db=db,
            )

    assert error.value.status_code == 401
    assert error.value.detail == "User account is unavailable."


def test_deleted_user_is_rejected(client):
    """A valid token cannot authenticate a deleted user."""

    user_id = create_test_user(client)

    credentials = create_credentials(user_id)

    session_factory = client.app.state.test_session_local

    # Delete the user from the database.
    with session_factory() as db:
        user = (
            db.query(User)
            .filter(User.user_id == user_id)
            .first()
        )

        assert user is not None

        db.delete(user)
        db.commit()

    # The JWT is still correctly signed, but its user no longer exists.
    with session_factory() as db:
        with pytest.raises(HTTPException) as error:
            get_current_user(
                credentials=credentials,
                db=db,
            )

    assert error.value.status_code == 401
    assert error.value.detail == "User account is unavailable."
