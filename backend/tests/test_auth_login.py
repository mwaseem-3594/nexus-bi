
import pytest

from backend.app.core import tokens
from backend.app.core.security import hash_password
from backend.app.models import User


TEST_EMAIL = "admin@nexusbi.test"
TEST_PASSWORD = "NexusBI-Test-Password-2026"


@pytest.fixture(autouse=True)
def test_jwt_secret(monkeypatch):
    """Use a test-only signing secret."""
    monkeypatch.setattr(
        tokens,
        "JWT_SECRET_KEY",
        "nexus-bi-test-secret-that-is-at-least-32-bytes",
    )


def create_test_user(
    client,
    email=TEST_EMAIL,
    password=TEST_PASSWORD,
    is_active=True,
):
    """Insert a user into the temporary test database."""

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        user = User(
            email=email,
            password_hash=hash_password(password),
            is_active=is_active,
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        return user.user_id


def test_successful_login(client):
    user_id = create_test_user(client)

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "success"
    assert body["message"] == "Login successful."

    assert body["data"]["token_type"] == "bearer"
    assert body["data"]["expires_in"] == 900
    assert body["data"]["access_token"]

    claims = tokens.decode_access_token(
        body["data"]["access_token"]
    )

    assert claims["sub"] == user_id


def test_login_normalizes_email(client):
    create_test_user(client)

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "  ADMIN@NEXUSBI.TEST  ",
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 200


def test_wrong_password_is_rejected(client):
    create_test_user(client)

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": TEST_EMAIL,
            "password": "Wrong-Password-2026",
        },
    )

    assert response.status_code == 401
    assert response.json()["error"]["message"] == (
        "Invalid email or password."
    )


def test_unknown_email_is_rejected(client):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "unknown@nexusbi.test",
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 401
    assert response.json()["error"]["message"] == (
        "Invalid email or password."
    )


def test_inactive_account_is_rejected(client):
    create_test_user(client, is_active=False)

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 401
    assert response.json()["error"]["message"] == (
        "Invalid email or password."
    )


def test_missing_password_is_rejected(client):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": TEST_EMAIL,
        },
    )

    assert response.status_code == 422

    body = response.json()

    assert body["status"] == "error"
    assert body["error"]["code"] == "REQUEST_VALIDATION_ERROR"


def test_invalid_email_is_rejected(client):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "not-an-email",
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 422


def test_extra_login_field_is_rejected(client):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
            "role": "admin",
        },
    )

    assert response.status_code == 422
