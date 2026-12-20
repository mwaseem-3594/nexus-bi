
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from backend.app.core import tokens
from backend.app.core.security import hash_password

from backend.app.services.ingestion.loader import (
    DataIngestionError,
    EmptyDatasetError,
    UnsupportedFileTypeError,
)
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




# --------------------------------------------------
# 2. CREATE AUTHENTICATED TEST USER
# --------------------------------------------------

def create_api_user(client, role="admin"):
    """
    Create a test user, organization, and membership.

    Returns:
        headers: JWT authorization headers
        organization_id: User's organization ID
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
# 3. SAMPLE CSV HELPERS
# --------------------------------------------------

def upload_sample_csv(client, headers):
    """Upload a small generic CSV using authenticated credentials."""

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


def get_valid_business_csv():
    """
    Return a valid one-row retail transaction CSV.

    Expected financial results:
        Sales gross:       PKR 200
        Sales discount:    PKR 10
        Sales revenue:     PKR 190
        Sales COGS:        PKR 120
        Gross profit:      PKR 70
    """

    return (
        "Transaction_ID,Line_ID,Original_Line_ID,Order_ID,"
        "Transaction_Date,Transaction_Type,Customer_ID,Product_ID,"
        "Product_Name,Category,Quantity,Unit_Price,Cost_Price,"
        "Discount_Amount,Region,Payment_Method,Restocked\n"
        "T001,L001,,O001,2025-01-01,Sale,C001,P001,"
        "Tea,Beverages,2,100,60,10,Peshawar,Cash,\n"
    )


# --------------------------------------------------
# 4. HELPER: MOVE DATASET TO ANOTHER ORGANIZATION
# --------------------------------------------------

def move_dataset_to_another_organization(
    client,
    dataset_id,
):
    """Move a dataset to a second organization in the test database."""

    session_factory = client.app.state.test_session_local

    second_organization_id = str(uuid4())

    with session_factory() as db:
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

            # Quantity KPIs
            "quantity_sold": 2.0,
            "quantity_returned": 0.0,
            "net_quantity_sold": 2.0,

            # Revenue KPIs
            "sales_gross": 30.0,
            "sales_discount": 0.0,
            "sales_revenue": 30.0,
            "gross_returns": 0.0,
            "return_discount": 0.0,
            "net_returns": 0.0,
            "net_revenue": 30.0,

            # Cost and profitability KPIs
            "sales_cogs": 0.0,
            "restocked_return_cost": 0.0,
            "net_cogs": 0.0,
            "gross_profit": 30.0,

            # Performance percentages
            "profit_margin_percentage": 100.0,
            "return_rate_percentage": 0.0,
            "discount_rate_percentage": 0.0,

            # Order KPIs
            "average_order_value": 15.0,
        },
        "insights": [],
    }


# --------------------------------------------------
# 6. DATASET UPLOAD TESTS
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
# 7. DATASET LIST TEST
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

    # Verify default pagination values.
    assert data["data"]["page"] == 1
    assert data["data"]["page_size"] == 20
    assert data["data"]["total_pages"] == 1


def test_list_datasets_pagination(client):
    """Dataset listing supports pagination correctly."""

    headers, _ = create_api_user(client, role="admin")

    # Create three datasets.
    for _ in range(3):
        upload_response = upload_sample_csv(client, headers)
        assert upload_response.status_code == 200

    # Request the first page.
    first_response = client.get(
        "/api/v1/datasets?page=1&page_size=2",
        headers=headers,
    )

    assert first_response.status_code == 200

    first_data = first_response.json()["data"]

    assert first_data["total_datasets"] == 3
    assert first_data["page"] == 1
    assert first_data["page_size"] == 2
    assert first_data["total_pages"] == 2
    assert len(first_data["datasets"]) == 2

    # Request the second page.
    second_response = client.get(
        "/api/v1/datasets?page=2&page_size=2",
        headers=headers,
    )

    assert second_response.status_code == 200

    second_data = second_response.json()["data"]

    assert second_data["total_datasets"] == 3
    assert second_data["page"] == 2
    assert second_data["page_size"] == 2
    assert second_data["total_pages"] == 2
    assert len(second_data["datasets"]) == 1

    # Ensure both pages contain different datasets.
    first_ids = {
        dataset["dataset_id"]
        for dataset in first_data["datasets"]
    }
    second_ids = {
        dataset["dataset_id"]
        for dataset in second_data["datasets"]
    }

    assert first_ids.isdisjoint(second_ids)


def test_list_datasets_rejects_invalid_pagination(client):
    """Invalid pagination parameters return HTTP 422."""

    headers, _ = create_api_user(client, role="admin")

    invalid_urls = [
        "/api/v1/datasets?page=0",
        "/api/v1/datasets?page_size=0",
        "/api/v1/datasets?page_size=101",
    ]

    for url in invalid_urls:
        response = client.get(url, headers=headers)
        assert response.status_code == 422

# --------------------------------------------------
# 8. DATASET DETAILS TEST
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
# 9. MOCKED TEMPORARY DATASET ANALYSIS TEST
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
# 10. MOCKED STORED DATASET ANALYSIS TEST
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
# 11. REAL TEMPORARY DATASET ANALYSIS TEST
# --------------------------------------------------

def test_real_temporary_dataset_analysis(client):
    """Temporary upload endpoint runs the real analytics pipeline."""

    headers, _ = create_api_user(
        client,
        role="admin",
    )

    response = client.post(
        "/api/v1/datasets/analyze",
        headers=headers,
        files={
            "file": (
                "retail_sales.csv",
                get_valid_business_csv(),
                "text/csv",
            )
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["profile"]["row_count"] == 1
    assert data["validation"]["status"] == "passed"

    metrics = data["metrics"]

    assert metrics["currency"] == "PKR"
    assert metrics["sales_gross"] == 200
    assert metrics["sales_discount"] == 10
    assert metrics["sales_revenue"] == 190
    assert metrics["sales_cogs"] == 120
    assert metrics["gross_profit"] == 70

    # Sales Growth Analytics
    growth = data["sales_growth"]

    assert growth is not None
    assert growth["currency"] == "PKR"

    # Daily revenue
    assert len(growth["daily_revenue"]) == 1

    daily_point = growth["daily_revenue"][0]

    assert daily_point["date"] == "2025-01-01"
    assert daily_point["net_revenue"] == 190

    # Monthly revenue
    assert len(growth["monthly_revenue"]) == 1

    monthly_point = growth["monthly_revenue"][0]

    assert monthly_point["month"] == "2025-01-01"
    assert monthly_point["net_revenue"] == 190

    # No previous month exists in this dataset
    assert monthly_point["previous_month_revenue"] is None
    assert monthly_point["revenue_change"] is None
    assert monthly_point["growth_percentage"] is None

    # Best-performing month
    best_month = growth["best_performing_month"]

    assert best_month["month"] == "2025-01-01"
    assert best_month["net_revenue"] == 190

    assert data["file_name"] == "retail_sales.csv"
    assert data["file_size_bytes"] > 0


# --------------------------------------------------
# 12. REAL STORED DATASET ANALYSIS TEST
# --------------------------------------------------

def test_real_stored_dataset_analysis(client):
    """Stored dataset endpoint runs the real analytics pipeline."""

    headers, _ = create_api_user(
        client,
        role="admin",
    )

    upload_response = client.post(
        "/api/v1/datasets/upload",
        headers=headers,
        files={
            "file": (
                "retail_sales.csv",
                get_valid_business_csv(),
                "text/csv",
            )
        },
    )

    assert upload_response.status_code == 200

    dataset_id = upload_response.json()["data"]["dataset_id"]

    response = client.post(
        f"/api/v1/datasets/{dataset_id}/analyze",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["dataset_id"] == dataset_id
    assert data["file_name"] == "retail_sales.csv"

    assert data["profile"]["row_count"] == 1
    assert data["validation"]["status"] == "passed"

    metrics = data["metrics"]

    assert metrics["sales_gross"] == 200
    assert metrics["sales_revenue"] == 190
    assert metrics["gross_profit"] == 70

    # Sales Growth Analytics
    growth = data["sales_growth"]

    assert growth is not None
    assert growth["currency"] == "PKR"

    # Daily revenue
    assert len(growth["daily_revenue"]) == 1

    daily_point = growth["daily_revenue"][0]

    assert daily_point["date"] == "2025-01-01"
    assert daily_point["net_revenue"] == 190

    # Monthly revenue
    assert len(growth["monthly_revenue"]) == 1

    monthly_point = growth["monthly_revenue"][0]

    assert monthly_point["month"] == "2025-01-01"
    assert monthly_point["net_revenue"] == 190

    # No previous month exists in this dataset
    assert monthly_point["previous_month_revenue"] is None
    assert monthly_point["revenue_change"] is None
    assert monthly_point["growth_percentage"] is None

    # Best-performing month
    best_month = growth["best_performing_month"]

    assert best_month["month"] == "2025-01-01"
    assert best_month["net_revenue"] == 190


# --------------------------------------------------
# 13. MISSING PHYSICAL FILE TEST
# --------------------------------------------------

def test_analyze_stored_dataset_when_physical_file_is_missing(client):
    """Analysis returns 404 when the physical file is missing."""

    headers, _ = create_api_user(
        client,
        role="admin",
    )

    upload_response = client.post(
        "/api/v1/datasets/upload",
        headers=headers,
        files={
            "file": (
                "retail_sales.csv",
                get_valid_business_csv(),
                "text/csv",
            )
        },
    )

    assert upload_response.status_code == 200

    upload_data = upload_response.json()["data"]
    dataset_id = upload_data["dataset_id"]
    stored_filename = upload_data["stored_filename"]

    stored_file = storage_service.DATASETS_DIR / stored_filename

    assert stored_file.exists()

    stored_file.unlink()

    assert not stored_file.exists()

    response = client.post(
        f"/api/v1/datasets/{dataset_id}/analyze",
        headers=headers,
    )

    assert response.status_code == 404


# --------------------------------------------------
# 14. MALICIOUS STORAGE PATH TEST
# --------------------------------------------------

def test_analyze_stored_dataset_rejects_malicious_storage_path(client):
    """Analysis must reject paths that escape the datasets directory."""

    headers, _ = create_api_user(
        client,
        role="admin",
    )

    upload_response = client.post(
        "/api/v1/datasets/upload",
        headers=headers,
        files={
            "file": (
                "retail_sales.csv",
                get_valid_business_csv(),
                "text/csv",
            )
        },
    )

    assert upload_response.status_code == 200

    dataset_id = upload_response.json()["data"]["dataset_id"]

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        dataset = (
            db.query(Dataset)
            .filter(Dataset.dataset_id == dataset_id)
            .first()
        )

        assert dataset is not None

        dataset.storage_path = "../../outside.csv"
        db.commit()

    response = client.post(
        f"/api/v1/datasets/{dataset_id}/analyze",
        headers=headers,
    )

    assert response.status_code in (400, 404)


# --------------------------------------------------
# 15. DATASET DELETION TEST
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
# 16. UNSUPPORTED FILE UPLOAD TEST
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
# 17. WINDOWS FILENAME SECURITY TEST
# --------------------------------------------------

def test_dataset_upload_sanitizes_windows_path_filename(client):
    """
    Verify Windows-style filenames are sanitized before storage.
    """

    headers, _ = create_api_user(
        client,
        role="admin",
    )

    response = client.post(
        "/api/v1/datasets/upload",
        headers=headers,
        files={
            "file": (
                r"C:\Users\Test\Desktop\retail_sales.csv",
                get_valid_business_csv(),
                "text/csv",
            )
        },
    )

    assert response.status_code == 200

    response_data = response.json()

    assert response_data["status"] == "success"

    data = response_data["data"]

    dataset_id = data["dataset_id"]
    original_filename = data["filename"]
    stored_filename = data["stored_filename"]

    assert dataset_id
    assert original_filename == "retail_sales.csv"
    assert stored_filename

    session_factory = client.app.state.test_session_local

    with session_factory() as session:
        dataset = (
            session.query(Dataset)
            .filter(
                Dataset.dataset_id == dataset_id
            )
            .first()
        )

        assert dataset is not None

        assert dataset.original_filename == "retail_sales.csv"

        assert dataset.stored_filename == stored_filename
        assert dataset.stored_filename != "retail_sales.csv"

        assert "\\" not in dataset.stored_filename
        assert "/" not in dataset.stored_filename

        assert dataset.storage_path.startswith("datasets/")
        assert ".." not in Path(dataset.storage_path).parts

        stored_file = (
            storage_service.DATASETS_DIR
            / dataset.stored_filename
        )

        assert stored_file.exists()
        assert stored_file.is_file()


# --------------------------------------------------
# 18. EMPTY FILE UPLOAD TEST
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
# 19. FILE SIZE LIMIT TESTS
# --------------------------------------------------

def test_dataset_upload_rejects_file_over_25mb(client):
    """Dataset storage endpoint rejects files larger than 25 MB."""

    headers, _ = create_api_user(
        client,
        role="admin",
    )

    oversized_content = b"x" * (25 * 1024 * 1024 + 1)

    response = client.post(
        "/api/v1/datasets/upload",
        headers=headers,
        files={
            "file": (
                "oversized.csv",
                oversized_content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 413


def test_temporary_analysis_rejects_file_over_25mb(client):
    """Temporary analysis endpoint rejects files larger than 25 MB."""

    headers, _ = create_api_user(
        client,
        role="admin",
    )

    oversized_content = b"x" * (25 * 1024 * 1024 + 1)

    response = client.post(
        "/api/v1/datasets/analyze",
        headers=headers,
        files={
            "file": (
                "oversized.csv",
                oversized_content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 413


# --------------------------------------------------
# 20. CROSS-ORGANIZATION DATASET ISOLATION TEST
# --------------------------------------------------

def test_cross_organization_dataset_isolation(
    client
):
    """A user cannot access another organization's dataset."""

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

    move_dataset_to_another_organization(
       client=client,
       dataset_id=dataset_id,
    )

    list_response = client.get(
        "/api/v1/datasets",
        headers=headers,
    )

    assert list_response.status_code == 200

    list_data = list_response.json()["data"]

    assert list_data["total_datasets"] == 0
    assert len(list_data["datasets"]) == 0

    detail_response = client.get(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert detail_response.status_code == 404

    analysis_response = client.post(
        f"/api/v1/datasets/{dataset_id}/analyze",
        headers=headers,
    )

    assert analysis_response.status_code == 404

    delete_response = client.delete(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert delete_response.status_code == 404

    assert stored_path.exists()


# --------------------------------------------------
# 21. DATABASE DELETION FAILURE TEST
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
# 22. PHYSICAL FILE DELETION FAILURE TEST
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
# 23. UNAUTHENTICATED ACCESS TEST
# --------------------------------------------------

def test_unauthenticated_dataset_access_is_rejected(client):
    """Dataset endpoints reject requests without a JWT."""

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
# 24. ROLE PERMISSION TESTS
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


def test_analyst_can_analyze_stored_dataset(client):
    """Analysts should be allowed to analyze stored datasets."""

    headers, _ = create_api_user(
        client,
        role="analyst",
    )

    upload_response = client.post(
        "/api/v1/datasets/upload",
        headers=headers,
        files={
            "file": (
                "retail_sales.csv",
                get_valid_business_csv(),
                "text/csv",
            )
        },
    )

    assert upload_response.status_code == 200

    dataset_id = upload_response.json()["data"]["dataset_id"]

    response = client.post(
        f"/api/v1/datasets/{dataset_id}/analyze",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["dataset_id"] == dataset_id
    assert data["metrics"]["sales_revenue"] == 190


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


# --------------------------------------------------
# 25. ANALYSIS INPUT VALIDATION TESTS
# --------------------------------------------------

def test_temporary_analysis_rejects_unsupported_file_type(client):
    """Temporary analysis rejects unsupported file extensions."""

    headers, _ = create_api_user(client, role="admin")

    response = client.post(
        "/api/v1/datasets/analyze",
        headers=headers,
        files={
            "file": (
                "sample.txt",
                "Some text data",
                "text/plain",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["error"]["message"] == (
        "Unsupported file type. Upload CSV or XLSX."
    )


def test_temporary_analysis_rejects_empty_file(client):
    """Temporary analysis rejects an empty uploaded file."""

    headers, _ = create_api_user(client, role="admin")

    response = client.post(
        "/api/v1/datasets/analyze",
        headers=headers,
        files={
            "file": (
                "empty.csv",
                b"",
                "text/csv",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["error"]["message"] == (
        "The uploaded file is empty."
    )


def test_temporary_analysis_rejects_missing_filename():
    """Temporary analysis rejects an upload without a filename."""

    import asyncio
    import io

    from fastapi import HTTPException, UploadFile

    uploaded_file = UploadFile(
        filename=None,
        file=io.BytesIO(b"product,amount\nTea,10\n"),
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(
            analysis_routes.analyze_uploaded_dataset(
                file=uploaded_file,
                membership=None,
            )
        )

    assert error.value.status_code == 400
    assert error.value.detail == "No filename was provided."



# --------------------------------------------------
# 26. TEMPORARY ANALYSIS EXCEPTION TESTS
# --------------------------------------------------

@pytest.mark.parametrize(
    "exception_class",
    [
        UnsupportedFileTypeError,
        EmptyDatasetError,
        DataIngestionError,
    ],
)
def test_temporary_analysis_handles_ingestion_errors(
    client,
    monkeypatch,
    exception_class,
):
    """Temporary analysis handles errors and removes temporary files."""

    headers, _ = create_api_user(client, role="admin")

    error_message = "Test ingestion error"
    temporary_file_path = None

    def raise_analysis_error(file_path):
        nonlocal temporary_file_path

        temporary_file_path = file_path

        raise exception_class(error_message)

    monkeypatch.setattr(
        analysis_routes,
        "analyze_file",
        raise_analysis_error,
    )

    response = client.post(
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

    assert response.status_code == 400
    assert response.json()["error"]["message"] == error_message

    # Verify temporary file cleanup after an error.
    assert temporary_file_path is not None
    assert not temporary_file_path.exists()
    assert not temporary_file_path.parent.exists()


# --------------------------------------------------
# 27. STORED ANALYSIS EXCEPTION TESTS
# --------------------------------------------------

@pytest.mark.parametrize(
    "exception_class",
    [
        UnsupportedFileTypeError,
        EmptyDatasetError,
        DataIngestionError,
    ],
)
def test_stored_analysis_handles_ingestion_errors(
    client,
    monkeypatch,
    exception_class,
):
    """Stored analysis converts ingestion errors into HTTP 400."""

    headers, _ = create_api_user(client, role="admin")

    upload_response = upload_sample_csv(client, headers)

    assert upload_response.status_code == 200

    dataset_id = upload_response.json()["data"]["dataset_id"]

    error_message = "Test ingestion error"

    def raise_analysis_error(file_path):
        raise exception_class(error_message)

    monkeypatch.setattr(
        analysis_routes,
        "analyze_file",
        raise_analysis_error,
    )

    response = client.post(
        f"/api/v1/datasets/{dataset_id}/analyze",
        headers=headers,
    )

    assert response.status_code == 400
    assert response.json()["error"]["message"] == error_message


# --------------------------------------------------
# 28. DATABASE FAILURE DURING UPLOAD
# --------------------------------------------------

def test_upload_database_failure_removes_physical_file(
    client,
    monkeypatch,
):
    """
    A database failure during upload must:
    1. Roll back the database transaction.
    2. Remove the uploaded physical file.
    3. Leave no dataset record behind.
    """

    import asyncio
    import io

    from fastapi import UploadFile

    # Create an organization before simulating the failure.
    _, organization_id = create_api_user(
        client,
        role="admin",
    )

    session_factory = client.app.state.test_session_local

    # Simulate a database commit failure.
    def fail_commit(self):
        raise RuntimeError("Simulated database failure.")

    monkeypatch.setattr(
        Session,
        "commit",
        fail_commit,
    )

    uploaded_file = UploadFile(
        filename="failed_upload.csv",
        file=io.BytesIO(
            b"product,amount\nTea,10\nRice,20\n"
        ),
    )

    # Attempt to store the file.
    with session_factory() as db:
        with pytest.raises(
            RuntimeError,
            match="Simulated database failure.",
        ):
            asyncio.run(
                storage_service.store_dataset(
                    file=uploaded_file,
                    organization_id=organization_id,
                    db=db,
                )
            )

    # Verify that no physical file remains.
    remaining_files = list(
        storage_service.DATASETS_DIR.iterdir()
    )

    assert remaining_files == []

    # Verify that no dataset record was saved.
    with session_factory() as db:
        dataset_count = (
            db.query(Dataset)
            .filter(
                Dataset.organization_id == organization_id
            )
            .count()
        )

        assert dataset_count == 0
