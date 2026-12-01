
import pytest

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from backend.app.main import app
from backend.app.core.database import Base, get_db

from backend.app.models import Dataset, Organization

from backend.app.api.routes import uploads as upload_routes
from backend.app.api.routes import analysis as analysis_routes

from backend.app.services.storage import (
    dataset_storage as storage_service,
)


# --------------------------------------------------
# TEST DATABASE AND API CLIENT
# --------------------------------------------------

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

    # 3. Redirect upload routes to temporary storage.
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

    # 4. Redirect analysis routes to temporary storage.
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

    # 5. Create a temporary SQLite database.
    database_path = tmp_path / "test_database.db"

    test_engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    Base.metadata.create_all(bind=test_engine)

    TestSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )

    # 6. Override the database dependency.
    def override_get_db():
        db = TestSessionLocal()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    # 7. Create the API test client.
    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        # 8. Restore the original database dependency.
        app.dependency_overrides.pop(get_db, None)

        # 9. Clean up the temporary database.
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


# --------------------------------------------------
# HELPER: UPLOAD SAMPLE CSV
# --------------------------------------------------

def upload_sample_csv(client):
    """Helper function to upload a small CSV file."""

    return client.post(
        "/api/v1/datasets/upload",
        files={
            "file": (
                "sample.csv",
                "product,amount\nTea,10\nRice,20\n",
                "text/csv",
            )
        },
    )


# --------------------------------------------------
# HELPER: MOVE DATASET TO ANOTHER ORGANIZATION
# --------------------------------------------------

def move_dataset_to_another_organization(
    tmp_path,
    dataset_id,
):
    """
    Move a dataset to a second organization for isolation testing.

    This modifies only the temporary test database.
    """

    database_path = tmp_path / "test_database.db"

    test_engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    TestSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )

    second_organization_id = (
        "00000000-0000-4000-8000-000000000002"
    )

    try:
        with TestSessionLocal() as db:

            # 1. Create another organization.
            second_organization = Organization(
                organization_id=second_organization_id,
                name="Second Test Organization",
            )

            db.add(second_organization)
            db.flush()

            # 2. Find the uploaded dataset.
            dataset = (
                db.query(Dataset)
                .filter(
                    Dataset.dataset_id == dataset_id
                )
                .first()
            )

            assert dataset is not None

            # 3. Change dataset ownership.
            dataset.organization_id = second_organization_id

            db.commit()

    finally:
        test_engine.dispose()


# --------------------------------------------------
# 1. TEST DATASET UPLOAD
# --------------------------------------------------

def test_upload_dataset(client):
    """Test permanent CSV upload."""

    response = upload_sample_csv(client)

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["message"]

    assert data["data"]["filename"] == "sample.csv"
    assert data["data"]["row_count"] == 2
    assert data["data"]["column_count"] == 2
    assert data["data"]["columns"] == ["product", "amount"]
    assert data["data"]["dataset_id"]


# --------------------------------------------------
# 2. TEST DATASET LIST
# --------------------------------------------------

def test_list_datasets(client):
    """Test retrieving the dataset list."""

    upload_response = upload_sample_csv(client)

    assert upload_response.status_code == 200

    response = client.get("/api/v1/datasets")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["message"]
    assert data["data"]["total_datasets"] == 1
    assert len(data["data"]["datasets"]) == 1
    assert data["data"]["datasets"][0]["filename"] == "sample.csv"


# --------------------------------------------------
# 3. TEST DATASET DETAILS
# --------------------------------------------------

def test_get_dataset_details(client):
    """Test retrieving one dataset by its ID."""

    upload_response = upload_sample_csv(client)

    dataset_id = upload_response.json()["data"]["dataset_id"]

    response = client.get(
        f"/api/v1/datasets/{dataset_id}"
    )

    assert response.status_code == 200

    data = response.json()["data"]["dataset"]

    assert data["dataset_id"] == dataset_id
    assert data["filename"] == "sample.csv"


# --------------------------------------------------
# 4. MOCK ANALYSIS RESPONSE
# --------------------------------------------------

def _mock_successful_analysis():
    """Return a complete successful analysis matching the API schema."""

    return {
        "status": "success",
        "message": "Dataset analysis completed successfully.",
        "profile": {
            "row_count": 2,
            "column_count": 2,
            "duplicate_row_count": 0,
            "columns": [
                {
                    "column_name": "product",
                    "data_type": "object",
                    "missing_count": 0,
                    "missing_percentage": 0.0,
                    "unique_count": 2,
                    "top_values": [
                        {"value": "Tea", "count": 1},
                        {"value": "Rice", "count": 1},
                    ],
                },
                {
                    "column_name": "amount",
                    "data_type": "int64",
                    "missing_count": 0,
                    "missing_percentage": 0.0,
                    "unique_count": 2,
                    "statistics": {
                        "min": 10,
                        "max": 20,
                        "mean": 15.0,
                        "median": 15.0,
                        "std": 7.071,
                    },
                },
            ],
        },
        "validation": {
            "status": "passed",
            "row_count": 2,
            "error_count": 0,
            "warning_count": 0,
            "errors": [],
            "warnings": [],
        },
        "metrics": {
            "currency": "PKR",
            "transaction_line_count": 2,
            "sales_line_count": 2,
            "return_line_count": 0,
            "total_orders": 2,
            "sales_gross": 30.0,
            "sales_discount": 0.0,
            "sales_revenue": 30.0,
            "gross_returns": 0.0,
            "return_discount": 0.0,
            "net_returns": 0.0,
            "net_revenue": 30.0,
            "sales_cogs": 0.0,
            "restocked_return_cost": 0.0,
            "net_cogs": 0.0,
            "gross_profit": 30.0,
            "profit_margin_percentage": 100.0,
            "average_order_value": 15.0,
        },
        "insights": [],
    }


# --------------------------------------------------
# 5. TEST TEMPORARY DATASET ANALYSIS
# --------------------------------------------------

def test_analyze_uploaded_dataset(client, monkeypatch):
    """Test analyzing a newly uploaded temporary dataset."""

    monkeypatch.setattr(
        analysis_routes,
        "analyze_file",
        lambda file_path: _mock_successful_analysis(),
    )

    response = client.post(
        "/api/v1/datasets/analyze",
        files={
            "file": (
                "sample.csv",
                "product,amount\nTea,10\nRice,20\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["metrics"]["net_revenue"] == 30
    assert data["file_name"] == "sample.csv"
    assert data["file_size_bytes"] > 0


# --------------------------------------------------
# 6. TEST STORED DATASET ANALYSIS
# --------------------------------------------------

def test_analyze_stored_dataset(client, monkeypatch):
    """Test analyzing a dataset that has already been stored."""

    upload_response = upload_sample_csv(client)

    dataset_id = upload_response.json()["data"]["dataset_id"]

    monkeypatch.setattr(
        analysis_routes,
        "analyze_file",
        lambda file_path: _mock_successful_analysis(),
    )

    response = client.post(
        f"/api/v1/datasets/{dataset_id}/analyze"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["dataset_id"] == dataset_id
    assert data["metrics"]["net_revenue"] == 30


# --------------------------------------------------
# 7. TEST DATASET DELETION
# --------------------------------------------------

def test_delete_dataset(client):
    """Test deleting a dataset and its physical file."""

    upload_response = upload_sample_csv(client)

    upload_data = upload_response.json()["data"]

    dataset_id = upload_data["dataset_id"]
    stored_filename = upload_data["stored_filename"]

    stored_path = (
        storage_service.DATASETS_DIR / stored_filename
    )

    assert stored_path.exists()

    response = client.delete(
        f"/api/v1/datasets/{dataset_id}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["data"]["file_deleted"] is True
    assert data["data"]["database_record_deleted"] is True

    assert not stored_path.exists()

    # Confirm that the database record is also deleted.
    detail_response = client.get(
        f"/api/v1/datasets/{dataset_id}"
    )

    assert detail_response.status_code == 404


# --------------------------------------------------
# 8. TEST UNSUPPORTED FILE UPLOAD
# --------------------------------------------------

def test_upload_rejects_unsupported_file(client):
    """Test that unsupported file types are rejected."""

    response = client.post(
        "/api/v1/datasets/upload",
        files={
            "file": (
                "sample.txt",
                "This is not a CSV file.",
                "text/plain",
            )
        },
    )

    assert response.status_code == 400


# --------------------------------------------------
# 9. TEST EMPTY FILE UPLOAD
# --------------------------------------------------

def test_upload_rejects_empty_file(client):
    """Test that empty files are rejected."""

    response = client.post(
        "/api/v1/datasets/upload",
        files={
            "file": (
                "empty.csv",
                "",
                "text/csv",
            )
        },
    )

    assert response.status_code == 400


# --------------------------------------------------
# 10. TEST CROSS-ORGANIZATION DATASET ISOLATION
# --------------------------------------------------

def test_cross_organization_dataset_isolation(
    client,
    tmp_path,
):
    """
    Verify that the development organization cannot access
    another organization's dataset.
    """

    # 1. Upload a dataset under the default organization.
    upload_response = upload_sample_csv(client)

    assert upload_response.status_code == 200

    upload_data = upload_response.json()["data"]

    dataset_id = upload_data["dataset_id"]
    stored_filename = upload_data["stored_filename"]

    stored_path = (
        storage_service.DATASETS_DIR / stored_filename
    )

    assert stored_path.exists()

    # 2. Move the dataset to another organization.
    move_dataset_to_another_organization(
        tmp_path=tmp_path,
        dataset_id=dataset_id,
    )

    # 3. The development organization must not see this dataset.
    list_response = client.get(
        "/api/v1/datasets"
    )

    assert list_response.status_code == 200

    list_data = list_response.json()["data"]

    assert list_data["total_datasets"] == 0
    assert len(list_data["datasets"]) == 0

    # 4. It must not retrieve the dataset details.
    detail_response = client.get(
        f"/api/v1/datasets/{dataset_id}"
    )

    assert detail_response.status_code == 404

    # 5. It must not analyze the dataset.
    analysis_response = client.post(
        f"/api/v1/datasets/{dataset_id}/analyze"
    )

    assert analysis_response.status_code == 404

    # 6. It must not delete the dataset.
    delete_response = client.delete(
        f"/api/v1/datasets/{dataset_id}"
    )

    assert delete_response.status_code == 404

    # 7. The physical file must remain untouched.
    assert stored_path.exists()


# --------------------------------------------------
# 11. TEST DATABASE DELETION FAILURE
# --------------------------------------------------

def test_delete_dataset_database_failure_preserves_file(
    client,
    monkeypatch,
):
    """
    Verify that a database deletion failure does not
    remove the physical dataset file.
    """

    # 1. Upload a dataset.
    upload_response = upload_sample_csv(client)

    assert upload_response.status_code == 200

    upload_data = upload_response.json()["data"]

    dataset_id = upload_data["dataset_id"]
    stored_filename = upload_data["stored_filename"]

    stored_path = (
        storage_service.DATASETS_DIR / stored_filename
    )

    assert stored_path.exists()

    # 2. Simulate a database commit failure.
    def fail_commit(self):
        raise RuntimeError("Simulated database failure.")

    monkeypatch.setattr(
        Session,
        "commit",
        fail_commit,
    )

    # 3. Attempt deletion.
    response = client.delete(
        f"/api/v1/datasets/{dataset_id}"
    )

    # 4. The API must return HTTP 500.
    assert response.status_code == 500

    # 5. The physical file must remain.
    assert stored_path.exists()

    # 6. The database record must remain after rollback.
    detail_response = client.get(
        f"/api/v1/datasets/{dataset_id}"
    )

    assert detail_response.status_code == 200


# --------------------------------------------------
# 12. TEST PHYSICAL FILE DELETION FAILURE
# --------------------------------------------------

def test_delete_dataset_file_failure_logs_error(
    client,
    monkeypatch,
    caplog,
):
    """
    Verify that a physical file deletion failure is
    logged and reported without restoring the DB record.
    """

    # 1. Upload a dataset.
    upload_response = upload_sample_csv(client)

    assert upload_response.status_code == 200

    upload_data = upload_response.json()["data"]

    dataset_id = upload_data["dataset_id"]
    stored_filename = upload_data["stored_filename"]

    stored_path = (
        storage_service.DATASETS_DIR / stored_filename
    )

    assert stored_path.exists()

    # 2. Preserve the original Path.unlink method.
    original_unlink = Path.unlink

    # 3. Simulate a permission error for this file only.
    def fail_file_deletion(self, *args, **kwargs):

        if self.resolve() == stored_path.resolve():
            raise PermissionError(
                "Simulated file deletion failure."
            )

        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(
        Path,
        "unlink",
        fail_file_deletion,
    )

    # 4. Attempt deletion.
    response = client.delete(
        f"/api/v1/datasets/{dataset_id}"
    )

    # 5. Database deletion should succeed.
    assert response.status_code == 200

    data = response.json()["data"]

    assert data["database_record_deleted"] is True
    assert data["file_deleted"] is False

    # 6. The physical file should still exist.
    assert stored_path.exists()

    # 7. The database record should no longer exist.
    detail_response = client.get(
        f"/api/v1/datasets/{dataset_id}"
    )

    assert detail_response.status_code == 404

    # 8. The failure must be logged.
    assert "file remains" in caplog.text
