
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from sqlalchemy.exc import OperationalError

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


# ==========================================
# DATABASE FIXTURE
# ==========================================

@pytest.fixture
def db_session(client):
    """Provide a database session using the isolated test database."""

    session_factory = app.state.test_session_local
    db = session_factory()

    try:
        yield db
    finally:
        db.close()


# ==========================================
# HELPER FUNCTION
# ==========================================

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


# ==========================================
# TEST 1: GENERATE REFRESH TOKEN
# ==========================================

def test_generate_refresh_token():
    """Refresh tokens should be random and unique."""

    token_one = generate_refresh_token()
    token_two = generate_refresh_token()

    assert isinstance(token_one, str)
    assert len(token_one) > 50
    assert token_one != token_two


# ==========================================
# TEST 2: HASH REFRESH TOKEN
# ==========================================

def test_hash_refresh_token():
    """The same token should always produce the same SHA-256 hash."""

    token = generate_refresh_token()

    hash_one = hash_refresh_token(token)
    hash_two = hash_refresh_token(token)

    assert hash_one == hash_two
    assert len(hash_one) == 64
    assert hash_one != token


# ==========================================
# TEST 3: REJECT EMPTY TOKEN
# ==========================================

def test_hash_rejects_empty_token():
    """Empty refresh tokens should not be hashed."""

    with pytest.raises(ValueError):
        hash_refresh_token("")


# ==========================================
# TEST 4: CREATE REFRESH SESSION
# ==========================================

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


# ==========================================
# TEST 5: ROTATE REFRESH TOKEN
# ==========================================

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


# ==========================================
# TEST 6: INVALID REFRESH TOKEN
# ==========================================

def test_invalid_refresh_token_is_rejected(db_session):
    """Unknown tokens should be rejected."""

    with pytest.raises(InvalidRefreshTokenError):
        rotate_refresh_token(
            db=db_session,
            raw_token="this-token-does-not-exist",
        )


# ==========================================
# TEST 7: EXPIRED REFRESH TOKEN
# ==========================================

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


# ==========================================
# TEST 8: TOKEN REUSE DETECTION
# ==========================================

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


# ==========================================
# TEST 9: LOGOUT
# ==========================================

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
        .filter(
            RefreshSession.user_id == user.user_id
        )
        .all()
    )

    assert len(sessions) == 2
    assert all(
        session.revoked_at is not None
        for session in sessions
    )


# ==========================================
# TEST 10: REVOKE ALL USER SESSIONS
# ==========================================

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
        .filter(
            RefreshSession.user_id == user.user_id
        )
        .all()
    )

    assert len(sessions) == 2
    assert all(
        session.revoked_at is not None
        for session in sessions
    )


# ==========================================
# TEST 11: CONCURRENT TOKEN ROTATION
# ==========================================


def test_concurrent_refresh_token_rotation(db_session):
    """
    Verify concurrent refresh-token rotation.

    Requirements:
    1. Exactly one request successfully rotates the original token.
    2. Only one replacement session is created.
    3. The winning replacement token remains active.
    4. The original token is revoked.
    """

    # Step 1: Create a test user.
    user = create_test_user(db_session)

    # Step 2: Create the original refresh token.
    original_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    # Step 3: Get the database session factory.
    session_factory = app.state.test_session_local

    # Step 4: Synchronize both worker threads.
    start_barrier = Barrier(2)

    # Step 5: Define the concurrent rotation function.
    def rotate_in_separate_session():

        db = session_factory()

        try:
            start_barrier.wait(timeout=10)

            new_token, returned_user_id = rotate_refresh_token(
                db=db,
                raw_token=original_token,
            )

            return (
                "success",
                new_token,
                returned_user_id,
            )

        except RefreshTokenReuseError:
            return ("reuse_detected", None, None)

        except InvalidRefreshTokenError:
            return ("invalid_token", None, None)

        except OperationalError as exc:

            if "locked" in str(exc).lower():
                return ("sqlite_locked", None, None)

            raise

        finally:
            db.close()

    # Step 6: Run both requests concurrently.
    with ThreadPoolExecutor(max_workers=2) as executor:

        futures = [
            executor.submit(rotate_in_separate_session)
            for _ in range(2)
        ]

        outcomes = [
            future.result(timeout=30)
            for future in futures
        ]

    # Step 7: Display the results.
    print("\nConcurrent rotation outcomes:")

    for outcome in outcomes:
        print(outcome[0])

    # Step 8: Exactly one request must succeed.
    successful_requests = [
        outcome
        for outcome in outcomes
        if outcome[0] == "success"
    ]

    assert len(successful_requests) == 1, (
        f"Expected one successful rotation. Results: {outcomes}"
    )

    # Get the replacement token from the winning request.
    winning_token = successful_requests[0][1]
    returned_user_id = successful_requests[0][2]

    assert returned_user_id == user.user_id

    # Step 9: Refresh database objects.
    db_session.expire_all()

    # Step 10: Retrieve all sessions for this user.
    sessions = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.user_id == user.user_id
        )
        .all()
    )

    # There should be exactly two records:
    # Original token + replacement token.
    assert len(sessions) == 2, (
        f"Expected 2 sessions, found {len(sessions)}"
    )

    # Step 11: Find the original token record.
    original_session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash
            == hash_refresh_token(original_token)
        )
        .first()
    )

    # Step 12: Find the winning replacement record.
    replacement_session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash
            == hash_refresh_token(winning_token)
        )
        .first()
    )

    # Step 13: Verify the original token was revoked.
    assert original_session is not None
    assert original_session.revoked_at is not None

    # Step 14: Verify the replacement token exists.
    assert replacement_session is not None

    # Step 15: The winning replacement must remain active.
    assert replacement_session.revoked_at is None, (
        "SECURITY/CONCURRENCY ISSUE: The winning replacement "
        "token was revoked during the concurrent request."
    )

    # Step 16: Exactly one session must remain active.
    active_sessions = [
        session
        for session in sessions
        if session.revoked_at is None
    ]

    assert len(active_sessions) == 1, (
        f"Expected one active session, found {len(active_sessions)}"
    )

    assert active_sessions[0].token_hash == hash_refresh_token(
        winning_token
    )

    print("\nTotal sessions:", len(sessions))
    print("Active sessions:", len(active_sessions))
    print("Winning replacement token remains active.")
    print("Concurrent refresh-token test completed.")

