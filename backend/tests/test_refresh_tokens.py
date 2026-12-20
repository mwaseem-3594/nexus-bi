
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import pytest

from sqlalchemy.exc import OperationalError

from backend.app.main import app
from backend.app.models import RefreshSession, User

from backend.app.services.auth.refresh_tokens import (
    generate_refresh_token,
    hash_refresh_token,
    create_refresh_session,
    rotate_refresh_token,
    revoke_refresh_token,
    revoke_user_sessions,
    InvalidRefreshTokenError,
    RefreshTokenReuseError,
)


# ============================================================
# TEST DATABASE FIXTURE
# ============================================================

@pytest.fixture
def db_session(client):
    """
    Create an isolated database session for each test.

    The client fixture initializes the temporary database
    and makes its session factory available through app.state.
    """

    session_factory = app.state.test_session_local
    db = session_factory()

    try:
        yield db
    finally:
        db.close()


# ============================================================
# TEST USER HELPER
# ============================================================

def create_test_user(db):
    """Create a test user in the database."""

    user = User(
        user_id=str(uuid4()),
        email=f"test_{uuid4().hex}@example.com",
        password_hash="test-password-hash",
        is_active=True,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


# ============================================================
# TEST 1: GENERATE REFRESH TOKEN
# ============================================================

def test_generate_refresh_token():

    token = generate_refresh_token()

    assert isinstance(token, str)
    assert len(token) > 50


# ============================================================
# TEST 2: HASH REFRESH TOKEN
# ============================================================

def test_hash_refresh_token():

    token = generate_refresh_token()

    first_hash = hash_refresh_token(token)
    second_hash = hash_refresh_token(token)

    assert first_hash == second_hash
    assert len(first_hash) == 64
    assert first_hash != token


# ============================================================
# TEST 3: REJECT EMPTY TOKEN HASH
# ============================================================

def test_hash_rejects_empty_token():

    with pytest.raises(ValueError):
        hash_refresh_token("")


# ============================================================
# TEST 4: CREATE REFRESH SESSION
# ============================================================

def test_create_refresh_session(db_session):

    user = create_test_user(db_session)

    raw_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash == hash_refresh_token(raw_token)
        )
        .first()
    )

    assert raw_token is not None
    assert session is not None
    assert session.user_id == user.user_id
    assert session.family_id is not None
    assert session.revoked_at is None
# ============================================================
# TEST 4B: ROLLBACK WHEN DATABASE COMMIT FAILS
# ============================================================

def test_create_refresh_session_rolls_back_when_commit_fails(
    db_session,
    monkeypatch,
):
    user = create_test_user(db_session)

    rollback_called = False

    # Keep the original rollback method.
    original_rollback = db_session.rollback

    # Simulate a database commit failure.
    def fail_commit():
        raise RuntimeError("Simulated database commit failure")

    # Track rollback and execute the real rollback.
    def tracked_rollback():
        nonlocal rollback_called

        rollback_called = True
        original_rollback()

    monkeypatch.setattr(db_session, "commit", fail_commit)
    monkeypatch.setattr(db_session, "rollback", tracked_rollback)

    # The original commit error should be raised again.
    with pytest.raises(
        RuntimeError,
        match="Simulated database commit failure",
    ):
        create_refresh_session(
            db=db_session,
            user_id=user.user_id,
        )

    # Verify rollback was called.
    assert rollback_called is True

    # Verify no incomplete refresh session was saved.
    sessions = (
        db_session.query(RefreshSession)
        .filter(RefreshSession.user_id == user.user_id)
        .all()
    )

    assert len(sessions) == 0

    # Verify the database session remains usable.
    existing_user = (
        db_session.query(User)
        .filter(User.user_id == user.user_id)
        .first()
    )

    assert existing_user is not None

# ============================================================
# TEST 5: SUCCESSFUL TOKEN ROTATION
# ============================================================

def test_rotate_refresh_token(db_session):

    user = create_test_user(db_session)

    original_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    new_token, returned_user_id = rotate_refresh_token(
        db=db_session,
        raw_token=original_token,
    )

    assert new_token != original_token
    assert returned_user_id == user.user_id

    original_session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash == hash_refresh_token(original_token)
        )
        .first()
    )

    replacement_session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash == hash_refresh_token(new_token)
        )
        .first()
    )

    assert original_session is not None
    assert original_session.revoked_at is not None

    assert replacement_session is not None
    assert replacement_session.revoked_at is None

    assert original_session.family_id == replacement_session.family_id
# ============================================================
# TEST 5B: ROLLBACK WHEN TOKEN ROTATION COMMIT FAILS
# ============================================================

def test_rotate_refresh_token_rolls_back_when_commit_fails(
    db_session,
    monkeypatch,
):
    user = create_test_user(db_session)

    original_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    rollback_called = False

    original_rollback = db_session.rollback

    # Simulate a failed database commit.
    def fail_commit():
        raise RuntimeError("Simulated rotation commit failure")

    # Track and execute the actual rollback.
    def tracked_rollback():
        nonlocal rollback_called

        rollback_called = True
        original_rollback()

    monkeypatch.setattr(db_session, "commit", fail_commit)
    monkeypatch.setattr(db_session, "rollback", tracked_rollback)

    # Rotation should fail and raise the original error.
    with pytest.raises(
        RuntimeError,
        match="Simulated rotation commit failure",
    ):
        rotate_refresh_token(
            db=db_session,
            raw_token=original_token,
        )

    assert rollback_called is True

    # Refresh ORM objects after rollback.
    db_session.expire_all()

    sessions = (
        db_session.query(RefreshSession)
        .filter(RefreshSession.user_id == user.user_id)
        .all()
    )

    # No replacement session should have been saved.
    assert len(sessions) == 1

    # The original token must remain active.
    assert sessions[0].revoked_at is None

    # The database session should remain usable.
    existing_user = (
        db_session.query(User)
        .filter(User.user_id == user.user_id)
        .first()
    )

    assert existing_user is not None

# ============================================================
# TEST 6: REJECT UNKNOWN REFRESH TOKEN
# ============================================================

def test_invalid_refresh_token_is_rejected(db_session):

    unknown_token = generate_refresh_token()

    with pytest.raises(InvalidRefreshTokenError):
        rotate_refresh_token(
            db=db_session,
            raw_token=unknown_token,
        )


# ============================================================
# TEST 7: REJECT EXPIRED REFRESH TOKEN
# ============================================================

def test_expired_refresh_token_is_rejected(db_session):

    user = create_test_user(db_session)

    raw_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash == hash_refresh_token(raw_token)
        )
        .first()
    )

    assert session is not None

    session.expires_at = (
        datetime.now(timezone.utc) - timedelta(days=1)
    )

    db_session.commit()

    with pytest.raises(InvalidRefreshTokenError):
        rotate_refresh_token(
            db=db_session,
            raw_token=raw_token,
        )

    db_session.expire_all()

    session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash == hash_refresh_token(raw_token)
        )
        .first()
    )

    assert session.revoked_at is not None


# ============================================================
# TEST 8: REUSE DETECTION REVOKES TOKEN FAMILY
# ============================================================

def test_reuse_of_old_token_revokes_family(db_session):

    user = create_test_user(db_session)

    original_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    # First rotation should succeed.
    replacement_token, _ = rotate_refresh_token(
        db=db_session,
        raw_token=original_token,
    )

    # Reusing the old token must trigger security protection.
    with pytest.raises(RefreshTokenReuseError):
        rotate_refresh_token(
            db=db_session,
            raw_token=original_token,
        )

    db_session.expire_all()

    sessions = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.user_id == user.user_id
        )
        .all()
    )

    assert len(sessions) == 2

    # Both original and replacement tokens must be revoked.
    assert all(session.revoked_at is not None for session in sessions)


# ============================================================
# TEST 9: LOGOUT REVOKES TOKEN FAMILY
# ============================================================

def test_logout_revokes_token_family(db_session):

    user = create_test_user(db_session)

    original_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    replacement_token, _ = rotate_refresh_token(
        db=db_session,
        raw_token=original_token,
    )

    revoke_refresh_token(
        db=db_session,
        raw_token=replacement_token,
    )

    db_session.expire_all()

    sessions = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.user_id == user.user_id
        )
        .all()
    )

    assert len(sessions) == 2
    assert all(session.revoked_at is not None for session in sessions)

# ============================================================
# TEST 9B: ROLLBACK WHEN TOKEN REVOCATION COMMIT FAILS
# ============================================================

def test_revoke_refresh_token_rolls_back_when_commit_fails(
    db_session,
    monkeypatch,
):
    user = create_test_user(db_session)

    raw_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    rollback_called = False
    original_rollback = db_session.rollback

    def fail_commit():
        raise RuntimeError("Simulated revocation commit failure")

    def tracked_rollback():
        nonlocal rollback_called
        rollback_called = True
        original_rollback()

    monkeypatch.setattr(db_session, "commit", fail_commit)
    monkeypatch.setattr(db_session, "rollback", tracked_rollback)

    with pytest.raises(
        RuntimeError,
        match="Simulated revocation commit failure",
    ):
        revoke_refresh_token(
            db=db_session,
            raw_token=raw_token,
        )

    assert rollback_called is True

    db_session.expire_all()

    session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash == hash_refresh_token(raw_token)
        )
        .first()
    )

    assert session is not None
    assert session.revoked_at is None

    # Confirm the session is still usable.
    assert db_session.query(User).filter(
        User.user_id == user.user_id
    ).first() is not None

# ============================================================
# TEST 10: REVOKE ALL USER SESSIONS
# ============================================================

def test_revoke_all_user_sessions(db_session):

    user = create_test_user(db_session)

    first_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    second_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    revoke_user_sessions(
        db=db_session,
        user_id=user.user_id,
    )

    db_session.expire_all()

    sessions = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.user_id == user.user_id
        )
        .all()
    )

    assert len(sessions) == 2
    assert all(session.revoked_at is not None for session in sessions)

# ============================================================
# TEST 10B: ROLLBACK WHEN REVOKING ALL USER SESSIONS FAILS
# ============================================================

def test_revoke_user_sessions_rolls_back_when_commit_fails(
    db_session,
    monkeypatch,
):
    user = create_test_user(db_session)

    create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    rollback_called = False
    original_rollback = db_session.rollback

    def fail_commit():
        raise RuntimeError("Simulated user-session revocation failure")

    def tracked_rollback():
        nonlocal rollback_called
        rollback_called = True
        original_rollback()

    monkeypatch.setattr(db_session, "commit", fail_commit)
    monkeypatch.setattr(db_session, "rollback", tracked_rollback)

    with pytest.raises(
        RuntimeError,
        match="Simulated user-session revocation failure",
    ):
        revoke_user_sessions(
            db=db_session,
            user_id=user.user_id,
        )

    assert rollback_called is True

    db_session.expire_all()

    sessions = (
        db_session.query(RefreshSession)
        .filter(RefreshSession.user_id == user.user_id)
        .all()
    )

    assert len(sessions) == 2
    assert all(session.revoked_at is None for session in sessions)

# ============================================================
# TEST 11: CONCURRENT REFRESH TOKEN ROTATION
# ============================================================

def test_concurrent_refresh_token_rotation(db_session):
    """
    Verify strict replay detection during concurrent requests.

    Expected behavior:

    1. Exactly one request rotates the original token.
    2. The second request detects reuse.
    3. Only one replacement session is created.
    4. Replay detection revokes the entire token family.
    5. No active sessions remain.
    """

    # Step 1: Create a test user.
    user = create_test_user(db_session)

    # Step 2: Create the original refresh token.
    original_token = create_refresh_session(
        db=db_session,
        user_id=user.user_id,
    )

    # Step 3: Get the test database session factory.
    session_factory = app.state.test_session_local

    # Step 4: Synchronize both worker threads.
    start_barrier = Barrier(2)

    # Step 5: Define the concurrent request.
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

    # Step 6: Execute two requests concurrently.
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

    # Step 8: Verify exactly one success and one replay detection.
    successful_requests = [
        outcome for outcome in outcomes
        if outcome[0] == "success"
    ]

    reuse_requests = [
        outcome for outcome in outcomes
        if outcome[0] == "reuse_detected"
    ]

    assert len(successful_requests) == 1, outcomes
    assert len(reuse_requests) == 1, outcomes

    # Step 9: Verify the successful request returned the correct user.
    winning_token = successful_requests[0][1]
    returned_user_id = successful_requests[0][2]

    assert returned_user_id == user.user_id

    # Step 10: Refresh database objects.
    db_session.expire_all()

    # Step 11: Retrieve all sessions for this user.
    sessions = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.user_id == user.user_id
        )
        .all()
    )

    # Step 12: Only two records should exist.
    assert len(sessions) == 2

    # Step 13: Find the original token record.
    original_session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash == hash_refresh_token(original_token)
        )
        .first()
    )

    # Step 14: Find the replacement token record.
    replacement_session = (
        db_session.query(RefreshSession)
        .filter(
            RefreshSession.token_hash == hash_refresh_token(winning_token)
        )
        .first()
    )

    assert original_session is not None
    assert replacement_session is not None

    # Step 15: Both tokens must be revoked after replay detection.
    assert original_session.revoked_at is not None
    assert replacement_session.revoked_at is not None

    # Step 16: No active sessions should remain.
    active_sessions = [
        session for session in sessions
        if session.revoked_at is None
    ]

    assert len(active_sessions) == 0

    print("\nTotal sessions:", len(sessions))
    print("Active sessions:", len(active_sessions))
