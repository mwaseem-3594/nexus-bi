
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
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
    monkeypatch.setattr(
        storage_service,
        "STORAGE_DIR",
        storage_dir,
    )
    monkeypatch.setattr(
        storage_service,
        "DATASETS_DIR",
        datasets_dir,
    )
    monkeypatch.setattr(
        storage_service,
        "ensure_storage_directories",
        lambda: None,
    )

    # 3. Redirect API routes to temporary storage.
    monkeypatch.setattr(
        upload_routes,
        "STORAGE_DIR",
        storage_dir,
    )
    monkeypatch.setattr(
        upload_routes,
        "DATASETS_DIR",
        datasets_dir,
    )
    monkeypatch.setattr(
        analysis_routes,
        "STORAGE_DIR",
        storage_dir,
    )
    monkeypatch.setattr(
        analysis_routes,
        "DATASETS_DIR",
        datasets_dir,
    )

    # 4. Create a temporary SQLite database.
    database_path = tmp_path / "test_database.db"

    test_engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    Base.metadata.create_all(bind=test_engine)

    # 5. Create a test database session factory.
    TestSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )

    # Make the session factory available to test helpers.
    app.state.test_session_local = TestSessionLocal

    # 6. Override the application's database dependency.
    def override_get_db():
        db = TestSessionLocal()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    # 7. Create the test client.
    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        # 8. Remove dependency overrides.
        app.dependency_overrides.pop(get_db, None)

        # 9. Remove the temporary session factory.
        if hasattr(app.state, "test_session_local"):
            delattr(app.state, "test_session_local")

        # 10. Clean up the test database.
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()
