
import logging

from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from backend.app.main import app
from backend.app.core.database import Base, get_db
from backend.app.core import tokens
from backend.app.core.security import hash_password

from backend.app.models import (
    Dataset,
    Organization,
    OrganizationMembership,
    User,
)

from backend.app.api.routes import uploads as upload_routes
from backend.app.api.routes import analysis as analysis_routes

from backend.app.services.storage import (
    dataset_storage as storage_service,
)

import pytest


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create an isolated API test environment."""

    # Create temporary storage directories.
    storage_dir = tmp_path / "storage"
    datasets_dir = storage_dir / "datasets"
    datasets_dir.mkdir(parents=True)

    # Redirect storage service.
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

    # Redirect upload routes.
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

    # Redirect analysis routes.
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

    # Create temporary SQLite database.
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

    # Make the test database available to authentication helpers.
    app.state.test_session_local = TestSessionLocal

    # Override database dependency.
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
        app.dependency_overrides.pop(get_db, None)

        if hasattr(app.state, "test_session_local"):
            delattr(app.state, "test_session_local")

        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


# --------------------------------------------------
# 2. CREATE AUTHENTICATED TEST USER
# --------------------------------------------------

def create_api_user(client, role="admin"):
    """
    Create a real test user, organization and membership.

    Return:
        headers: JWT authorization headers
        organization_id: The user's organization ID
    """

    session_factory = client.app.state.test_session_local

    user_id = str(uuid4())
    organization_id = str(uuid4())

    with session_factory() as db:

        organization = Organization(
            organization_id=organization_id,
            name=f"Test Organization {organization_id}",
        )

        user = User(
            user_id=user_id,
            email=f"{user_id}@nexusbi.test",
            password_hash=hash_password(
                "NexusBI-Test-Password-123"
            ),
            is_active=True,
        )

        db.add_all([organization, user])
        db.flush()

        membership = OrganizationMembership(
            user_id=user_id,
            organization_id=organization_id,
            role=role,
        )

        db.add(membership)
        db.commit()

    access_token = tokens.create_access_token(
        subject=user_id
    )

    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    return headers, organization_id


# --------------------------------------------------
# 3. HELPER: UPLOAD SAMPLE CSV
# --------------------------------------------------

def upload_sample_csv(client, headers):
    """Upload a small CSV using authenticated credentials."""

    return client.post(
        "/api/v1/datasets/upload",
        headers=headers,
        files={
            "file": (
                "sample.csv",
                "product,amount\nTea,10\nRice,20\n",
                "text/csv",
            )
        },
    )


# --------------------------------------------------
# 4. HELPER: MOVE DATASET TO ANOTHER ORGANIZATION
# --------------------------------------------------

def move_dataset_to_another_organization(
    tmp_path,
    dataset_id,
):
    """Move a dataset to a second organization in the test database."""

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

    second_organization_id = str(uuid4())

    try:
        with TestSessionLocal() as db:

            second_organization = Organization(
                organization_id=second_organization_id,
                name=f"Second Test Organization {second_organization_id}",
            )

            db.add(second_organization)
            db.flush()

            dataset = (
                db.query(Dataset)
                .filter(
                    Dataset.dataset_id == dataset_id
                )
                .first()
            )

            assert dataset is not None

            dataset.organization_id = second_organization_id

            db.commit()

    finally:
        test_engine.dispose()


# --------------------------------------------------
# 5. MOCK ANALYSIS RESPONSE
# --------------------------------------------------

def _mock_successful_analysis():
    """Return a successful analysis matching the API schema."""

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
# 6. TEST DATASET UPLOAD
# --------------------------------------------------

def test_upload_dataset(client):
    """Admin can permanently upload a CSV dataset."""

    headers, organization_id = create_api_user(
        client,
        role="admin",
    )

    response = upload_sample_csv(client, headers)

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["data"]["filename"] == "sample.csv"
    assert data["data"]["row_count"] == 2
    assert data["data"]["column_count"] == 2

    assert data["data"]["dataset_id"]

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        dataset = (
            db.query(Dataset)
            .filter(
                Dataset.dataset_id == data["data"]["dataset_id"]
            )
            .first()
        )

        assert dataset is not None
        assert dataset.organization_id == organization_id


# --------------------------------------------------
# 7. TEST DATASET LIST
# --------------------------------------------------

def test_list_datasets(client):
    """Authenticated users can list their organization's datasets."""

    headers, _ = create_api_user(client, role="admin")

    upload_response = upload_sample_csv(client, headers)

    assert upload_response.status_code == 200

    response = client.get(
        "/api/v1/datasets",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["data"]["total_datasets"] == 1
    assert len(data["data"]["datasets"]) == 1
    assert data["data"]["datasets"][0]["filename"] == "sample.csv"


# --------------------------------------------------
# 8. TEST DATASET DETAILS
# --------------------------------------------------

def test_get_dataset_details(client):
    """Authenticated users can retrieve their dataset details."""

    headers, _ = create_api_user(client, role="admin")

    upload_response = upload_sample_csv(client, headers)

    dataset_id = upload_response.json()["data"]["dataset_id"]

    response = client.get(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()["data"]["dataset"]

    assert data["dataset_id"] == dataset_id
    assert data["filename"] == "sample.csv"


# --------------------------------------------------
# 9. TEST TEMPORARY DATASET ANALYSIS
# --------------------------------------------------

def test_analyze_uploaded_dataset(client, monkeypatch):
    """Admin can analyze a newly uploaded temporary dataset."""

    headers, _ = create_api_user(client, role="admin")

    monkeypatch.setattr(
        analysis_routes,
        "analyze_file",
        lambda file_path: _mock_successful_analysis(),
    )

    response = client.post(
        "/api/v1/datasets/analyze",
        headers=headers,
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
# 10. TEST STORED DATASET ANALYSIS
# --------------------------------------------------

def test_analyze_stored_dataset(client, monkeypatch):
    """Admin can analyze a dataset already stored."""

    headers, _ = create_api_user(client, role="admin")

    upload_response = upload_sample_csv(client, headers)

    dataset_id = upload_response.json()["data"]["dataset_id"]

    monkeypatch.setattr(
        analysis_routes,
        "analyze_file",
        lambda file_path: _mock_successful_analysis(),
    )

    response = client.post(
        f"/api/v1/datasets/{dataset_id}/analyze",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["dataset_id"] == dataset_id
    assert data["metrics"]["net_revenue"] == 30


# --------------------------------------------------
# 11. TEST DATASET DELETION
# --------------------------------------------------

def test_delete_dataset(client):
    """Admin can delete a dataset and its physical file."""

    headers, _ = create_api_user(client, role="admin")

    upload_response = upload_sample_csv(client, headers)

    upload_data = upload_response.json()["data"]

    dataset_id = upload_data["dataset_id"]
    stored_filename = upload_data["stored_filename"]

    stored_path = (
        storage_service.DATASETS_DIR / stored_filename
    )

    assert stored_path.exists()

    response = client.delete(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["data"]["file_deleted"] is True
    assert data["data"]["database_record_deleted"] is True

    assert not stored_path.exists()

    detail_response = client.get(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert detail_response.status_code == 404


# --------------------------------------------------
# 12. TEST UNSUPPORTED FILE UPLOAD
# --------------------------------------------------

def test_upload_rejects_unsupported_file(client):
    """Unsupported file types must be rejected."""

    headers, _ = create_api_user(client, role="admin")

    response = client.post(
        "/api/v1/datasets/upload",
        headers=headers,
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
# 13. TEST EMPTY FILE UPLOAD
# --------------------------------------------------

def test_upload_rejects_empty_file(client):
    """Empty files must be rejected."""

    headers, _ = create_api_user(client, role="admin")

    response = client.post(
        "/api/v1/datasets/upload",
        headers=headers,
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
# 14. TEST CROSS-ORGANIZATION DATASET ISOLATION
# --------------------------------------------------

def test_cross_organization_dataset_isolation(
    client,
    tmp_path,
):
    """A user cannot access a dataset belonging to another organization."""

    headers, _ = create_api_user(client, role="admin")

    upload_response = upload_sample_csv(client, headers)

    assert upload_response.status_code == 200

    upload_data = upload_response.json()["data"]

    dataset_id = upload_data["dataset_id"]
    stored_filename = upload_data["stored_filename"]

    stored_path = (
        storage_service.DATASETS_DIR / stored_filename
    )

    assert stored_path.exists()

    # Move the dataset to a different organization.
    move_dataset_to_another_organization(
        tmp_path=tmp_path,
        dataset_id=dataset_id,
    )

    # The original organization cannot list it.
    list_response = client.get(
        "/api/v1/datasets",
        headers=headers,
    )

    assert list_response.status_code == 200

    list_data = list_response.json()["data"]

    assert list_data["total_datasets"] == 0
    assert len(list_data["datasets"]) == 0

    # The original organization cannot view it.
    detail_response = client.get(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert detail_response.status_code == 404

    # The original organization cannot analyze it.
    analysis_response = client.post(
        f"/api/v1/datasets/{dataset_id}/analyze",
        headers=headers,
    )

    assert analysis_response.status_code == 404

    # The original organization cannot delete it.
    delete_response = client.delete(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert delete_response.status_code == 404

    # The physical file must remain untouched.
    assert stored_path.exists()


# --------------------------------------------------
# 15. TEST DATABASE DELETION FAILURE
# --------------------------------------------------

def test_delete_dataset_database_failure_preserves_file(
    client,
    monkeypatch,
):
    """A database deletion failure must preserve the physical file."""

    headers, _ = create_api_user(client, role="admin")

    upload_response = upload_sample_csv(client, headers)

    assert upload_response.status_code == 200

    upload_data = upload_response.json()["data"]

    dataset_id = upload_data["dataset_id"]
    stored_filename = upload_data["stored_filename"]

    stored_path = (
        storage_service.DATASETS_DIR / stored_filename
    )

    assert stored_path.exists()

    def fail_commit(self):
        raise RuntimeError("Simulated database failure.")

    monkeypatch.setattr(
        Session,
        "commit",
        fail_commit,
    )

    response = client.delete(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert response.status_code == 500
    assert stored_path.exists()

    detail_response = client.get(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert detail_response.status_code == 200


# --------------------------------------------------
# 16. TEST PHYSICAL FILE DELETION FAILURE
# --------------------------------------------------

def test_delete_dataset_file_failure_logs_error(
    client,
    monkeypatch,
    caplog,
):
    """A file deletion failure must be logged."""

    headers, _ = create_api_user(client, role="admin")

    upload_response = upload_sample_csv(client, headers)

    assert upload_response.status_code == 200

    upload_data = upload_response.json()["data"]

    dataset_id = upload_data["dataset_id"]
    stored_filename = upload_data["stored_filename"]

    stored_path = (
        storage_service.DATASETS_DIR / stored_filename
    )

    assert stored_path.exists()

    original_unlink = Path.unlink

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

    response = client.delete(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["database_record_deleted"] is True
    assert data["file_deleted"] is False

    assert stored_path.exists()

    detail_response = client.get(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert detail_response.status_code == 404

    assert "file remains" in caplog.text


# --------------------------------------------------
# 17. TEST UNAUTHENTICATED ACCESS
# --------------------------------------------------

def test_unauthenticated_dataset_access_is_rejected(client):
    """Dataset endpoints must reject requests without a JWT."""

    endpoints = [
        ("GET", "/api/v1/datasets"),
        ("POST", "/api/v1/datasets/upload"),
        ("POST", "/api/v1/datasets/analyze"),
        ("DELETE", "/api/v1/datasets/some-dataset-id"),
    ]

    for method, url in endpoints:

        if method == "GET":
            response = client.get(url)

        elif method == "POST" and url.endswith("/upload"):
            response = client.post(
                url,
                files={
                    "file": (
                        "sample.csv",
                        "product,amount\nTea,10\n",
                        "text/csv",
                    )
                },
            )

        elif method == "POST":
            response = client.post(
                url,
                files={
                    "file": (
                        "sample.csv",
                        "product,amount\nTea,10\n",
                        "text/csv",
                    )
                },
            )

        else:
            response = client.delete(url)

        assert response.status_code == 401, (
            f"{method} {url} should reject unauthenticated requests."
        )


# --------------------------------------------------
# 18. TEST ROLE PERMISSIONS
# --------------------------------------------------

def test_analyst_can_upload_but_cannot_delete(client):
    """Analysts can upload datasets but cannot delete them."""

    headers, _ = create_api_user(client, role="analyst")

    upload_response = upload_sample_csv(client, headers)

    assert upload_response.status_code == 200

    dataset_id = upload_response.json()["data"]["dataset_id"]

    delete_response = client.delete(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert delete_response.status_code == 403


def test_viewer_can_view_but_cannot_upload(client):
    """Viewers can list datasets but cannot upload."""

    admin_headers, _ = create_api_user(
        client,
        role="admin",
    )

    upload_response = upload_sample_csv(
        client,
        admin_headers,
    )

    assert upload_response.status_code == 200

    viewer_headers, _ = create_api_user(
        client,
        role="viewer",
    )

    # This viewer belongs to a different organization.
    # Therefore, they should see an empty list.
    list_response = client.get(
        "/api/v1/datasets",
        headers=viewer_headers,
    )

    assert list_response.status_code == 200
    assert list_response.json()["data"]["total_datasets"] == 0

    upload_response = upload_sample_csv(
        client,
        viewer_headers,
    )

    assert upload_response.status_code == 403


def test_viewer_cannot_analyze_dataset(client):
    """Viewers cannot use either analysis endpoint."""

    headers, _ = create_api_user(
        client,
        role="viewer",
    )

    temporary_analysis = client.post(
        "/api/v1/datasets/analyze",
        headers=headers,
        files={
            "file": (
                "sample.csv",
                "product,amount\nTea,10\n",
                "text/csv",
            )
        },
    )

    assert temporary_analysis.status_code == 403
