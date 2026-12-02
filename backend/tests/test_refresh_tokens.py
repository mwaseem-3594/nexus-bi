
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from backend.app.main import app
from backend.app.models import RefreshSession, User

from backend.app.services.auth.refresh_tokens import (
    InvalidRefreshTokenError,
    RefreshTokenReuseError,
    create_refresh_session,
    generate_refresh_token,
    hash_refresh_token,
    revoke_refresh_token,
    revoke_user_sessions,
    rotate_refresh_token,
)


@pytest.fixture
def db_session(client):
    """Provide a database session using the isolated test database."""

    session_factory = app.state.test_session_local
    db = session_factory()

    try:
        yield db
    finally:
        db.close()


def create_test_user(db):
    """Create a user for refresh-token tests."""

    user = User(
        user_id=str(uuid4()),
        email=f"test-{uuid4().hex}@example.com",
        password_hash="test-password-hash",
        is_active=True,
    )

    db.add(user)
    db.commit()

    return user


def test_generate_refresh_token():
    """Refresh tokens should be random and unique."""

    token_one = generate_refresh_token()
    token_two = generate_refresh_token()

    assert isinstance(token_one, str)
    assert len(token_one) > 50
    assert token_one != token_two


def test_hash_refresh_token():
    """The same token should always produce the same SHA-256 hash."""

    token = generate_refresh_token()

    hash_one = hash_refresh_token(token)
    hash_two = hash_refresh_token(token)

    assert hash_one == hash_two
    assert len(hash_one) == 64
    assert hash_one != token


def test_hash_rejects_empty_token():
    """Empty refresh tokens should not be hashed."""

    with pytest.raises(ValueError):
        hash_refresh_token("")


def test_create_refresh_session(db_session):
    """Creating a session should store only the token hash."""

    user = create_test_user(db_session)

    raw_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    stored_session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash
            == hash_refresh_token(raw_token)
        )
        .first()
    )

    assert stored_session is not None
    assert stored_session.user_id == user.user_id
    assert stored_session.family_id is not None
    assert stored_session.revoked_at is None
    assert stored_session.token_hash != raw_token


def test_rotate_refresh_token(db_session):
    """Successful rotation should revoke the old token."""

    user = create_test_user(db_session)

    old_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    old_session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash
            == hash_refresh_token(old_token)
        )
        .first()
    )

    old_family_id = old_session.family_id

    new_token, returned_user_id = rotate_refresh_token(
        db=db_session,
        raw_token=old_token,
    )

    old_session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash
            == hash_refresh_token(old_token)
        )
        .first()
    )

    new_session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash
            == hash_refresh_token(new_token)
        )
        .first()
    )

    assert returned_user_id == user.user_id
    assert new_token != old_token
    assert old_session.revoked_at is not None
    assert new_session is not None
    assert new_session.revoked_at is None
    assert new_session.family_id == old_family_id


def test_invalid_refresh_token_is_rejected(db_session):
    """Unknown tokens should be rejected."""

    with pytest.raises(InvalidRefreshTokenError):
        rotate_refresh_token(
            db=db_session,
            raw_token="this-token-does-not-exist",
        )


def test_expired_refresh_token_is_rejected(db_session):
    """Expired tokens should be rejected and their family revoked."""

    user = create_test_user(db_session)

    token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash
            == hash_refresh_token(token)
        )
        .first()
    )

    session.expires_at = (
        datetime.now(timezone.utc) - timedelta(days=1)
    )

    db_session.commit()

    with pytest.raises(InvalidRefreshTokenError):
        rotate_refresh_token(
            db=db_session,
            raw_token=token,
        )

    db_session.refresh(session)

    assert session.revoked_at is not None


def test_reuse_of_old_token_revokes_family(db_session):
    """Reusing a rotated token should revoke its entire family."""

    user = create_test_user(db_session)

    old_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    new_token, _ = rotate_refresh_token(
        db=db_session,
        raw_token=old_token,
    )

    with pytest.raises(RefreshTokenReuseError):
        rotate_refresh_token(
            db=db_session,
            raw_token=old_token,
        )

    old_session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash
            == hash_refresh_token(old_token)
        )
        .first()
    )

    new_session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash
            == hash_refresh_token(new_token)
        )
        .first()
    )

    assert old_session.revoked_at is not None
    assert new_session.revoked_at is not None


def test_logout_revokes_token_family(db_session):
    """Logging out should revoke the presented token's family."""

    user = create_test_user(db_session)

    old_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    new_token, _ = rotate_refresh_token(
        db=db_session,
        raw_token=old_token,
    )

    revoke_refresh_token(
        db=db_session,
        raw_token=new_token,
    )

    sessions = (
        db_session.query(RefreshSession)
        .filter(RefreshSession.user_id == user.user_id)
        .all()
    )

    assert len(sessions) == 2
    assert all(session.revoked_at is not None for session in sessions)


def test_revoke_all_user_sessions(db_session):
    """Revoking a user should revoke all their refresh sessions."""

    user = create_test_user(db_session)

    create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    revoke_user_sessions(
        db=db_session,
        user_id=user.user_id,
    )

    sessions = (
        db_session.query(RefreshSession)
        .filter(RefreshSession.user_id == user.user_id)
        .all()
    )

    assert len(sessions) == 2
    assert all(session.revoked_at is not None for session in sessions)
