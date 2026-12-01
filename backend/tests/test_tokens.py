
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from backend.app.core import tokens


@pytest.fixture
def jwt_secret(monkeypatch):
    """Provide a test-only JWT secret."""
    monkeypatch.setattr(
        tokens,
        "JWT_SECRET_KEY",
        "test-secret-key-that-is-at-least-32-bytes-long",
    )


def test_create_and_decode_access_token(jwt_secret):
    token = tokens.create_access_token("test-user-123")

    claims = tokens.decode_access_token(token)

    assert claims["sub"] == "test-user-123"
    assert claims["iss"] == tokens.JWT_ISSUER
    assert claims["aud"] == tokens.JWT_AUDIENCE
    assert "exp" in claims
    assert "iat" in claims
    assert "jti" in claims


def test_access_token_expires_after_15_minutes(jwt_secret):
    token = tokens.create_access_token("test-user-123")

    claims = tokens.decode_access_token(token)

    assert claims["exp"] - claims["iat"] == 15 * 60


def test_each_token_has_unique_id(jwt_secret):
    first_token = tokens.create_access_token("test-user-123")
    second_token = tokens.create_access_token("test-user-123")

    first_claims = tokens.decode_access_token(first_token)
    second_claims = tokens.decode_access_token(second_token)

    assert first_claims["jti"] != second_claims["jti"]


def test_expired_token_is_rejected(jwt_secret):
    now = datetime.now(timezone.utc)

    expired_payload = {
        "sub": "test-user-123",
        "iss": tokens.JWT_ISSUER,
        "aud": tokens.JWT_AUDIENCE,
        "iat": now - timedelta(minutes=20),
        "exp": now - timedelta(minutes=5),
        "jti": "expired-token-id",
    }

    expired_token = jwt.encode(
        expired_payload,
        tokens.get_signing_key(),
        algorithm=tokens.JWT_ALGORITHM,
    )

    with pytest.raises(tokens.TokenValidationError):
        tokens.decode_access_token(expired_token)


def test_tampered_token_is_rejected(jwt_secret):
    token = tokens.create_access_token("test-user-123")

    header, payload, signature = token.split(".")

    replacement = "A" if signature[0] != "A" else "B"
    tampered_signature = replacement + signature[1:]
    tampered_token = f"{header}.{payload}.{tampered_signature}"

    with pytest.raises(tokens.TokenValidationError):
        tokens.decode_access_token(tampered_token)


def test_token_signed_with_wrong_secret_is_rejected(jwt_secret):
    token = tokens.create_access_token("test-user-123")

    tokens.JWT_SECRET_KEY = "another-test-secret-that-is-also-32-bytes-long"

    with pytest.raises(tokens.TokenValidationError):
        tokens.decode_access_token(token)


def test_token_without_required_claim_is_rejected(jwt_secret):
    now = datetime.now(timezone.utc)

    incomplete_payload = {
        "sub": "test-user-123",
        "iss": tokens.JWT_ISSUER,
        "aud": tokens.JWT_AUDIENCE,
        "iat": now,
        "exp": now + timedelta(minutes=15),
        # jti is intentionally missing
    }

    incomplete_token = jwt.encode(
        incomplete_payload,
        tokens.get_signing_key(),
        algorithm=tokens.JWT_ALGORITHM,
    )

    with pytest.raises(tokens.TokenValidationError):
        tokens.decode_access_token(incomplete_token)


def test_missing_jwt_secret_is_rejected(monkeypatch):
    monkeypatch.setattr(tokens, "JWT_SECRET_KEY", None)

    with pytest.raises(tokens.TokenConfigurationError):
        tokens.create_access_token("test-user-123")


def test_weak_jwt_secret_is_rejected(monkeypatch):
    monkeypatch.setattr(tokens, "JWT_SECRET_KEY", "too-short")

    with pytest.raises(tokens.TokenConfigurationError):
        tokens.create_access_token("test-user-123")


def test_empty_subject_is_rejected(jwt_secret):
    with pytest.raises(ValueError):
        tokens.create_access_token("")
