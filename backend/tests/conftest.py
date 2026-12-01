
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.main import app
from backend.app.core.database import Base, get_db

from backend.app.api.routes import uploads as upload_routes
from backend.app.api.routes import analysis as analysis_routes

from backend.app.services.storage import (
    dataset_storage as storage_service,
)


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create an isolated API test environment."""

    # Create temporary storage directories.
    storage_dir = tmp_path / "storage"
    datasets_dir = storage_dir / "datasets"
    datasets_dir.mkdir(parents=True)

    # Redirect storage service to temporary storage.
    monkeypatch.setattr(storage_service, "STORAGE_DIR", storage_dir)
    monkeypatch.setattr(storage_service, "DATASETS_DIR", datasets_dir)
    monkeypatch.setattr(
        storage_service,
        "ensure_storage_directories",
        lambda: None,
    )

    # Redirect API routes to temporary storage.
    monkeypatch.setattr(upload_routes, "STORAGE_DIR", storage_dir)
    monkeypatch.setattr(upload_routes, "DATASETS_DIR", datasets_dir)
    monkeypatch.setattr(analysis_routes, "STORAGE_DIR", storage_dir)
    monkeypatch.setattr(analysis_routes, "DATASETS_DIR", datasets_dir)

    # Create a temporary SQLite database.
    database_path = tmp_path / "test_database.db"

    test_engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    Base.metadata.create_all(bind=test_engine)

    # Create a session factory for the test database.
    TestSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )

    # Make the test database session factory accessible
    # to authentication tests.
    app.state.test_session_local = TestSessionLocal

    # Override the database dependency.
    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        # Remove the database dependency override.
        app.dependency_overrides.pop(get_db, None)

        # Remove the test session factory from application state.
        if hasattr(app.state, "test_session_local"):
            delattr(app.state, "test_session_local")

        # Clean up the temporary database.
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()
