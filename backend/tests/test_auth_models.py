
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Iterator
from uuid import uuid4

from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base
from backend.app.models import (
    Dataset,
    Organization,
    OrganizationMembership,
    RefreshSession,
    User,
)


def make_test_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    # Enable foreign-key enforcement for SQLite tests.
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()

    Base.metadata.create_all(engine)

    return engine


@contextmanager
def database_session() -> Iterator[Session]:
    engine = make_test_engine()

    try:
        with Session(engine) as db:
            yield db
    finally:
        engine.dispose()


def test_auth_models_create_and_relationships_work():
    with database_session() as db:
        org = Organization(name="Test Retailer")
        user = User(
            email="admin@example.com",
            password_hash="argon2-hash",
        )

        membership = OrganizationMembership(
            role="admin",
            organization=org,
            user=user,
        )

        session = RefreshSession(
            user=user,
            family_id=str(uuid4()),
            token_hash="a" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )

        dataset = Dataset(
            organization=org,
            original_filename="sales.csv",
            stored_filename="random.csv",
            storage_path="storage/datasets/random.csv",
            file_type=".csv",
            file_size_bytes=100,
        )

        db.add_all([membership, session, dataset])
        db.commit()

        loaded_user = db.scalar(
            select(User).where(User.email == "admin@example.com")
        )

        assert loaded_user is not None
        assert loaded_user.memberships[0].organization.name == "Test Retailer"
        assert loaded_user.refresh_sessions[0].token_hash == "a" * 64
        assert loaded_user.refresh_sessions[0].family_id is not None
        assert loaded_user.memberships[0].role == "admin"
        assert (
            loaded_user.memberships[0]
            .organization.datasets[0]
            .original_filename
            == "sales.csv"
        )


def test_duplicate_membership_for_same_user_and_org_is_rejected():
    with database_session() as db:
        user = User(
            email="person@example.com",
            password_hash="hash",
        )
        org = Organization(name="Another Retailer")

        db.add_all([user, org])
        db.flush()

        db.add_all([
            OrganizationMembership(
                user=user,
                organization=org,
                role="admin",
            ),
            OrganizationMembership(
                user=user,
                organization=org,
                role="viewer",
            ),
        ])

        try:
            db.commit()
            raise AssertionError("Duplicate membership should not be allowed")
        except IntegrityError:
            db.rollback()


def test_invalid_membership_role_is_rejected():
    with database_session() as db:
        user = User(
            email="role@example.com",
            password_hash="hash",
        )
        org = Organization(name="Role Test Org")

        db.add_all([user, org])
        db.flush()

        db.add(
            OrganizationMembership(
                user=user,
                organization=org,
                role="owner",
            )
        )

        try:
            db.commit()
            raise AssertionError("Invalid role should not be allowed")
        except IntegrityError:
            db.rollback()
