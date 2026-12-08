
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from backend.app.main import app
from backend.app.core.database import Base, get_db
from backend.app.core import tokens

from backend.app.api.routes import uploads as upload_routes
from backend.app.api.routes import analysis as analysis_routes

from backend.app.services.storage import (
    dataset_storage as storage_service,
)


@pytest.fixture(autouse=True)
def test_jwt_secret(monkeypatch):
    """Use a test-only JWT signing secret."""

    monkeypatch.setattr(
        tokens,
        "JWT_SECRET_KEY",
        "nexus-bi-test-secret-that-is-at-least-32-bytes",
    )


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create an isolated API test environment."""

    # 1. Create temporary storage directories.
    storage_dir = tmp_path / "storage"
    datasets_dir = storage_dir / "datasets"
    datasets_dir.mkdir(parents=True)

    # 2. Redirect storage service to temporary storage.
    monkeypatch.setattr(storage_service, "STORAGE_DIR", storage_dir)
    monkeypatch.setattr(storage_service, "DATASETS_DIR", datasets_dir)
    monkeypatch.setattr(
        storage_service,
        "ensure_storage_directories",
        lambda: None,
    )

    # 3. Redirect API routes to temporary storage.
    monkeypatch.setattr(upload_routes, "STORAGE_DIR", storage_dir)
    monkeypatch.setattr(upload_routes, "DATASETS_DIR", datasets_dir)
    monkeypatch.setattr(analysis_routes, "STORAGE_DIR", storage_dir)
    monkeypatch.setattr(analysis_routes, "DATASETS_DIR", datasets_dir)

    # 4. Create an isolated SQLite database.
    database_path = tmp_path / "test_database.db"

    test_engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    # Enforce foreign keys, matching the application database.
    @event.listens_for(test_engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()

    TestSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )

    # Preserve existing application state.
    missing = object()

    previous_override = app.dependency_overrides.get(get_db, missing)
    previous_session_factory = getattr(
        app.state,
        "test_session_local",
        missing,
    )

    schema_created = False

    try:
        # 5. Create the database schema.
        Base.metadata.create_all(bind=test_engine)
        schema_created = True

        # 6. Expose the test session factory to test helpers.
        app.state.test_session_local = TestSessionLocal

        # 7. Override the database dependency.
        def override_get_db():
            db = TestSessionLocal()

            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db

        # 8. Create the API test client.
        with TestClient(app) as test_client:
            yield test_client

    finally:
        # 9. Restore the previous dependency override.
        if previous_override is missing:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

        # 10. Restore previous application state.
        if previous_session_factory is missing:
            if hasattr(app.state, "test_session_local"):
                delattr(app.state, "test_session_local")
        else:
            app.state.test_session_local = previous_session_factory

        # 11. Clean up database resources.
        try:
            if schema_created:
                Base.metadata.drop_all(bind=test_engine)
        finally:
            test_engine.dispose()
