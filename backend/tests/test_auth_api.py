
from datetime import datetime, timedelta, timezone

import pytest

from backend.app.api.routes.auth import (
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
)
from backend.app.core import tokens
from backend.app.core.config import AUTH_COOKIE_PATH
from backend.app.core.security import hash_password
from backend.app.models import RefreshSession, User
from backend.app.services.auth.refresh_tokens import hash_refresh_token


TEST_EMAIL = "auth-api@nexusbi.test"
TEST_PASSWORD = "NexusBI-API-Test-Password-2026"


@pytest.fixture(autouse=True)
def test_jwt_secret(monkeypatch):
    """Use a test-only JWT signing secret."""

    monkeypatch.setattr(
        tokens,
        "JWT_SECRET_KEY",
        "nexus-bi-test-secret-that-is-at-least-32-bytes",
    )


def create_test_user(client, is_active=True):
    """Create a test user in the temporary database."""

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


def login_user(client):
    """Log in and return the response."""

    create_test_user(client)

    return client.post(
        "/api/v1/auth/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
        },
    )


def get_csrf_token(client):
    """Read the CSRF cookie for test requests."""

    return client.cookies.get(CSRF_COOKIE_NAME)


def get_refresh_token(client):
    """Read the refresh cookie for test verification."""

    return client.cookies.get(REFRESH_COOKIE_NAME)


def refresh_request(client):
    """Send a refresh request with the current CSRF token."""

    csrf_token = get_csrf_token(client)

    return client.post(
        "/api/v1/auth/refresh",
        headers={
            "X-CSRF-Token": csrf_token,
        },
    )


# --------------------------------------------------
# LOGIN COOKIE TESTS
# --------------------------------------------------

def test_login_sets_refresh_and_csrf_cookies(client):
    response = login_user(client)

    assert response.status_code == 200

    refresh_token = get_refresh_token(client)
    csrf_token = get_csrf_token(client)

    assert refresh_token
    assert csrf_token

    cookie_headers = response.headers.get_list("set-cookie")

    refresh_cookie = next(
        cookie for cookie in cookie_headers
        if cookie.startswith(f"{REFRESH_COOKIE_NAME}=")
    )

    csrf_cookie = next(
        cookie for cookie in cookie_headers
        if cookie.startswith(f"{CSRF_COOKIE_NAME}=")
    )

    assert "httponly" in refresh_cookie.lower()
    assert "httponly" not in csrf_cookie.lower()

    assert f"Path={AUTH_COOKIE_PATH}" in refresh_cookie
    assert f"Path={AUTH_COOKIE_PATH}" in csrf_cookie

    assert "samesite=lax" in refresh_cookie.lower()
    assert "samesite=lax" in csrf_cookie.lower()


# --------------------------------------------------
# CSRF PROTECTION TESTS
# --------------------------------------------------

def test_refresh_rejects_missing_csrf_header(client):
    login_user(client)

    response = client.post(
        "/api/v1/auth/refresh",
    )

    assert response.status_code == 403
    assert response.json()["error"]["message"] == (
        "CSRF validation failed."
    )


def test_refresh_rejects_invalid_csrf_header(client):
    login_user(client)

    response = client.post(
        "/api/v1/auth/refresh",
        headers={
            "X-CSRF-Token": "incorrect-csrf-token",
        },
    )

    assert response.status_code == 403


# --------------------------------------------------
# REFRESH TOKEN TESTS
# --------------------------------------------------

def test_successful_refresh_rotates_refresh_token(client):
    login_response = login_user(client)

    assert login_response.status_code == 200

    old_refresh_token = get_refresh_token(client)
    old_csrf_token = get_csrf_token(client)

    response = refresh_request(client)

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "success"
    assert body["message"] == (
        "Access token refreshed successfully."
    )

    assert body["data"]["access_token"]
    assert body["data"]["expires_in"] == 900

    new_refresh_token = get_refresh_token(client)
    new_csrf_token = get_csrf_token(client)

    assert new_refresh_token
    assert new_refresh_token != old_refresh_token

    assert new_csrf_token
    assert new_csrf_token != old_csrf_token


def test_reuse_of_old_refresh_token_is_rejected(client):
    login_user(client)

    old_refresh_token = get_refresh_token(client)

    first_refresh = refresh_request(client)

    assert first_refresh.status_code == 200

    new_refresh_token = get_refresh_token(client)

    assert new_refresh_token != old_refresh_token

    # Simulate an attacker or client presenting
    # the previously rotated refresh token.
    client.cookies.set(
        REFRESH_COOKIE_NAME,
        old_refresh_token,
        path=AUTH_COOKIE_PATH,
    )

    response = refresh_request(client)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == (
        "REFRESH_TOKEN_REUSE"
    )

    # The entire family must now be revoked.
    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        old_session = (
            db.query(RefreshSession)
            .filter(
                RefreshSession.token_hash
                == hash_refresh_token(old_refresh_token)
            )
            .first()
        )

        assert old_session is not None

        family_sessions = (
            db.query(RefreshSession)
            .filter(
                RefreshSession.family_id == old_session.family_id
            )
            .all()
        )

        assert len(family_sessions) >= 2

        assert all(
            session.revoked_at is not None
            for session in family_sessions
        )


def test_inactive_user_cannot_refresh(client):
    user_id = create_test_user(client)

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
        },
    )

    assert login_response.status_code == 200

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        user = (
            db.query(User)
            .filter(User.user_id == user_id)
            .first()
        )

        user.is_active = False
        db.commit()

    response = refresh_request(client)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == (
        "INVALID_SESSION"
    )

    with session_factory() as db:
        sessions = (
            db.query(RefreshSession)
            .filter(RefreshSession.user_id == user_id)
            .all()
        )

        assert sessions
        assert all(
            session.revoked_at is not None
            for session in sessions
        )


def test_invalid_refresh_token_is_rejected(client):
    login_user(client)

    client.cookies.set(
        REFRESH_COOKIE_NAME,
        "invalid-refresh-token",
        path=AUTH_COOKIE_PATH,
    )

    response = refresh_request(client)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == (
        "INVALID_REFRESH_TOKEN"
    )


def test_expired_refresh_token_is_rejected(client):
    login_user(client)

    refresh_token = get_refresh_token(client)

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        session = (
            db.query(RefreshSession)
            .filter(
                RefreshSession.token_hash
                == hash_refresh_token(refresh_token)
            )
            .first()
        )

        assert session is not None

        session.expires_at = (
            datetime.now(timezone.utc) - timedelta(minutes=1)
        )

        db.commit()

    response = refresh_request(client)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == (
        "INVALID_REFRESH_TOKEN"
    )

    with session_factory() as db:
        session = (
            db.query(RefreshSession)
            .filter(
                RefreshSession.token_hash
                == hash_refresh_token(refresh_token)
            )
            .first()
        )

        assert session.revoked_at is not None


# --------------------------------------------------
# LOGOUT TESTS
# --------------------------------------------------

def test_logout_revokes_token_family_and_clears_cookies(client):
    login_user(client)

    refresh_token = get_refresh_token(client)

    assert refresh_token

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        session = (
            db.query(RefreshSession)
            .filter(
                RefreshSession.token_hash
                == hash_refresh_token(refresh_token)
            )
            .first()
        )

        assert session is not None
        family_id = session.family_id

    csrf_token = get_csrf_token(client)

    response = client.post(
        "/api/v1/auth/logout",
        headers={
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "success"
    assert body["message"] == "Logout successful."

    cookie_headers = response.headers.get_list("set-cookie")

    assert any(
        cookie.startswith(f"{REFRESH_COOKIE_NAME}=")
        and "max-age=0" in cookie.lower()
        for cookie in cookie_headers
    )

    assert any(
        cookie.startswith(f"{CSRF_COOKIE_NAME}=")
        and "max-age=0" in cookie.lower()
        for cookie in cookie_headers
    )

    with session_factory() as db:
        family_sessions = (
            db.query(RefreshSession)
            .filter(RefreshSession.family_id == family_id)
            .all()
        )

        assert family_sessions

        assert all(
            session.revoked_at is not None
            for session in family_sessions
        )
