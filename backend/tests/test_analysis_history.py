
from uuid import uuid4

import pytest

from backend.app.core import tokens
from backend.app.core.security import hash_password
from backend.app.models import (
    AnalysisRun,
    Organization,
    OrganizationMembership,
    User,
)
from backend.app.api.routes import analysis as analysis_routes


# --------------------------------------------------
# TEST HELPERS
# --------------------------------------------------

def create_api_user(client, role="admin"):
    """Create a user and organization for API testing."""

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
            password_hash=hash_password("NexusBI-Test-Password-123"),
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

    access_token = tokens.create_access_token(subject=user_id)

    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    return headers, organization_id


def create_user_for_existing_org(client, organization_id, role="viewer"):
    """Create another user in an existing organization."""

    session_factory = client.app.state.test_session_local

    user_id = str(uuid4())

    with session_factory() as db:
        user = User(
            user_id=user_id,
            email=f"{user_id}@nexusbi.test",
            password_hash=hash_password("NexusBI-Test-Password-123"),
            is_active=True,
        )

        db.add(user)
        db.flush()

        membership = OrganizationMembership(
            user_id=user_id,
            organization_id=organization_id,
            role=role,
        )

        db.add(membership)
        db.commit()

    access_token = tokens.create_access_token(subject=user_id)

    return {
        "Authorization": f"Bearer {access_token}"
    }


def get_valid_business_csv():
    """Return a valid business dataset."""

    return (
        "Transaction_ID,Line_ID,Original_Line_ID,Order_ID,"
        "Transaction_Date,Transaction_Type,Customer_ID,Product_ID,"
        "Product_Name,Category,Quantity,Unit_Price,Cost_Price,"
        "Discount_Amount,Region,Payment_Method,Restocked\n"
        "T001,L001,,O001,2025-01-01,Sale,C001,P001,"
        "Tea,Beverages,2,100,60,10,Peshawar,Cash,\n"
    )


def get_mock_analysis():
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
        "data_quality": {
            "status": "passed",
            "row_count": 2,
            "column_count": 2,
            "missing_value_count": 0,
            "duplicate_row_count": 0,
            "issues": [],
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
            "quantity_sold": 2.0,
            "quantity_returned": 0.0,
            "net_quantity_sold": 2.0,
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
            "return_rate_percentage": 0.0,
            "discount_rate_percentage": 0.0,
            "average_order_value": 15.0,
        },
        "insights": [],
    }


def analyze_temporary_file(client, headers, monkeypatch):
    """Submit a temporary CSV analysis."""

    monkeypatch.setattr(
        analysis_routes,
        "analyze_file",
        lambda file_path: get_mock_analysis(),
    )

    return client.post(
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


def upload_sample_dataset(client, headers):
    """Upload a dataset and return its dataset ID."""

    response = client.post(
        "/api/v1/datasets/upload",
        headers=headers,
        files={
            "file": (
                "business.csv",
                get_valid_business_csv(),
                "text/csv",
            )
        },
    )

    assert response.status_code in (200, 201), response.text

    def find_dataset_id(value):
        if isinstance(value, dict):
            if value.get("dataset_id"):
                return value["dataset_id"]

            for item in value.values():
                result = find_dataset_id(item)
                if result:
                    return result

        elif isinstance(value, list):
            for item in value:
                result = find_dataset_id(item)
                if result:
                    return result

        return None

    dataset_id = find_dataset_id(response.json())

    assert dataset_id is not None, response.json()

    return dataset_id


# --------------------------------------------------
# 1. TEMPORARY ANALYSIS HISTORY
# --------------------------------------------------

def test_temporary_analysis_creates_history(client, monkeypatch):
    headers, organization_id = create_api_user(client)

    response = analyze_temporary_file(
        client,
        headers,
        monkeypatch,
    )

    assert response.status_code == 200

    history_response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=headers,
    )

    assert history_response.status_code == 200

    data = history_response.json()["data"]

    assert data["total_analyses"] == 1

    analysis = data["analyses"][0]

    assert analysis["dataset_id"] is None
    assert analysis["source_filename"] == "sample.csv"
    assert analysis["status"] == "success"
    assert analysis["file_size_bytes"] > 0


# --------------------------------------------------
# 2. STORED DATASET ANALYSIS HISTORY
# --------------------------------------------------

def test_stored_dataset_analysis_creates_history(client, monkeypatch):
    headers, organization_id = create_api_user(client)

    dataset_id = upload_sample_dataset(client, headers)

    monkeypatch.setattr(
        analysis_routes,
        "analyze_file",
        lambda file_path: get_mock_analysis(),
    )

    response = client.post(
        f"/api/v1/datasets/{dataset_id}/analyze",
        headers=headers,
    )

    assert response.status_code == 200

    history_response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=headers,
        params={"dataset_id": dataset_id},
    )

    assert history_response.status_code == 200

    data = history_response.json()["data"]

    assert data["total_analyses"] == 1

    analysis = data["analyses"][0]

    assert analysis["dataset_id"] == dataset_id
    assert analysis["status"] == "success"
    assert analysis["source_filename"] == "business.csv"


# --------------------------------------------------
# 3. ANALYSIS HISTORY DETAIL
# --------------------------------------------------

def test_analysis_history_detail_returns_full_result(
    client,
    monkeypatch,
):
    headers, organization_id = create_api_user(client)

    analyze_response = analyze_temporary_file(
        client,
        headers,
        monkeypatch,
    )

    assert analyze_response.status_code == 200

    history_response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=headers,
    )

    analysis_id = history_response.json()["data"]["analyses"][0][
        "analysis_id"
    ]

    detail_response = client.get(
        f"/api/v1/datasets/analysis-history/{analysis_id}",
        headers=headers,
    )

    assert detail_response.status_code == 200

    analysis = detail_response.json()["data"]["analysis"]

    assert analysis["analysis_id"] == analysis_id
    assert analysis["result"]["status"] == "success"
    assert analysis["result"]["metrics"]["currency"] == "PKR"
    assert analysis["result"]["metrics"]["net_revenue"] == 30.0


# --------------------------------------------------
# 4. ORGANIZATION ISOLATION
# --------------------------------------------------

def test_organization_cannot_access_another_org_history(
    client,
    monkeypatch,
):
    first_headers, first_org_id = create_api_user(client)

    analyze_response = analyze_temporary_file(
        client,
        first_headers,
        monkeypatch,
    )

    assert analyze_response.status_code == 200

    history_response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=first_headers,
    )

    analysis_id = history_response.json()["data"]["analyses"][0][
        "analysis_id"
    ]

    second_headers, second_org_id = create_api_user(client)

    other_history = client.get(
        "/api/v1/datasets/analysis-history",
        headers=second_headers,
    )

    assert other_history.status_code == 200
    assert other_history.json()["data"]["total_analyses"] == 0

    other_detail = client.get(
        f"/api/v1/datasets/analysis-history/{analysis_id}",
        headers=second_headers,
    )

    assert other_detail.status_code == 404


# --------------------------------------------------
# 5. PAGINATION
# --------------------------------------------------

def test_analysis_history_pagination(client, monkeypatch):
    headers, organization_id = create_api_user(client)

    for _ in range(3):
        response = analyze_temporary_file(
            client,
            headers,
            monkeypatch,
        )

        assert response.status_code == 200

    response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=headers,
        params={
            "page": 1,
            "page_size": 2,
        },
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["total_analyses"] == 3
    assert data["page"] == 1
    assert data["page_size"] == 2
    assert data["total_pages"] == 2
    assert len(data["analyses"]) == 2

    second_page = client.get(
        "/api/v1/datasets/analysis-history",
        headers=headers,
        params={
            "page": 2,
            "page_size": 2,
        },
    )

    assert second_page.status_code == 200

    second_data = second_page.json()["data"]

    assert second_data["total_analyses"] == 3
    assert second_data["page"] == 2
    assert len(second_data["analyses"]) == 1


# --------------------------------------------------
# 6. VIEWER CAN READ ANALYSIS HISTORY
# --------------------------------------------------

def test_viewer_can_read_analysis_history(client, monkeypatch):
    admin_headers, organization_id = create_api_user(client)

    response = analyze_temporary_file(
        client,
        admin_headers,
        monkeypatch,
    )

    assert response.status_code == 200

    viewer_headers = create_user_for_existing_org(
        client,
        organization_id,
        role="viewer",
    )

    history_response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=viewer_headers,
    )

    assert history_response.status_code == 200
    assert history_response.json()["data"]["total_analyses"] == 1


# --------------------------------------------------
# 7. VIEWER CANNOT RUN ANALYSIS
# --------------------------------------------------

def test_viewer_cannot_run_analysis(client, monkeypatch):
    headers, organization_id = create_api_user(
        client,
        role="viewer",
    )

    response = analyze_temporary_file(
        client,
        headers,
        monkeypatch,
    )

    assert response.status_code == 403

    history_response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=headers,
    )

    assert history_response.status_code == 200
    assert history_response.json()["data"]["total_analyses"] == 0


# --------------------------------------------------
# 8. DATASET DELETION PRESERVES ANALYSIS HISTORY
# --------------------------------------------------

def test_dataset_deletion_preserves_analysis_history(
    client,
    monkeypatch,
):
    """Deleting a dataset must not delete its analysis history."""

    headers, _ = create_api_user(client, role="admin")

    # Upload a dataset.
    dataset_id = upload_sample_dataset(client, headers)

    # Analyze the stored dataset.
    monkeypatch.setattr(
        analysis_routes,
        "analyze_file",
        lambda file_path: get_mock_analysis(),
    )

    analyze_response = client.post(
        f"/api/v1/datasets/{dataset_id}/analyze",
        headers=headers,
    )

    assert analyze_response.status_code == 200

    # Find the analysis record.
    history_response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=headers,
        params={"dataset_id": dataset_id},
    )

    assert history_response.status_code == 200

    analysis = history_response.json()["data"]["analyses"][0]
    analysis_id = analysis["analysis_id"]

    # Delete the dataset.
    delete_response = client.delete(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert delete_response.status_code == 200

    # The analysis history must still exist.
    detail_response = client.get(
        f"/api/v1/datasets/analysis-history/{analysis_id}",
        headers=headers,
    )

    assert detail_response.status_code == 200

    saved_analysis = detail_response.json()["data"]["analysis"]

    assert saved_analysis["analysis_id"] == analysis_id
    assert saved_analysis["dataset_id"] is None
    assert saved_analysis["status"] == "success"
    assert saved_analysis["result"]["status"] == "success"


# --------------------------------------------------
# 9. DATASET HISTORY FILTERING
# --------------------------------------------------

def test_analysis_history_dataset_filter(client, monkeypatch):
    """Dataset filtering must return only matching analyses."""

    headers, _ = create_api_user(client, role="admin")

    # Upload two different datasets.
    first_dataset_id = upload_sample_dataset(client, headers)
    second_dataset_id = upload_sample_dataset(client, headers)

    # Mock the analysis function.
    monkeypatch.setattr(
        analysis_routes,
        "analyze_file",
        lambda file_path: get_mock_analysis(),
    )

    # Analyze the first dataset.
    first_response = client.post(
        f"/api/v1/datasets/{first_dataset_id}/analyze",
        headers=headers,
    )

    assert first_response.status_code == 200

    # Analyze the second dataset.
    second_response = client.post(
        f"/api/v1/datasets/{second_dataset_id}/analyze",
        headers=headers,
    )

    assert second_response.status_code == 200

    # Request history for the first dataset only.
    history_response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=headers,
        params={"dataset_id": first_dataset_id},
    )

    assert history_response.status_code == 200

    data = history_response.json()["data"]

    assert data["total_analyses"] == 1
    assert len(data["analyses"]) == 1
    assert data["analyses"][0]["dataset_id"] == first_dataset_id


# --------------------------------------------------
# 10. UNAUTHENTICATED ANALYSIS HISTORY ACCESS
# --------------------------------------------------

def test_unauthenticated_user_cannot_access_analysis_history(client):
    """Analysis history endpoints require authentication."""

    # Try to access the history list without a token.
    history_response = client.get(
        "/api/v1/datasets/analysis-history"
    )

    assert history_response.status_code == 401

    # Try to access analysis details without a token.
    detail_response = client.get(
        f"/api/v1/datasets/analysis-history/{uuid4()}"
    )

    assert detail_response.status_code == 401



# --------------------------------------------------
# ASK NEXUS V1
# --------------------------------------------------

def create_saved_analysis_for_ask_nexus(
    client,
    headers,
    monkeypatch,
):
    response = analyze_temporary_file(
        client,
        headers,
        monkeypatch,
    )

    assert response.status_code == 200, response.text

    history = client.get(
        "/api/v1/datasets/analysis-history",
        headers=headers,
    )

    assert history.status_code == 200

    return history.json()["data"]["analyses"][0]["analysis_id"]


def test_ask_nexus_returns_saved_net_revenue(client, monkeypatch):
    headers, _ = create_api_user(client)

    analysis_id = create_saved_analysis_for_ask_nexus(
        client,
        headers,
        monkeypatch,
    )

    response = client.post(
        f"/api/v1/ask-nexus/{analysis_id}/ask",
        headers=headers,
        json={"question": "What was my net revenue?"},
    )

    assert response.status_code == 200, response.text

    data = response.json()

    assert data["analysis_id"] == analysis_id
    assert data["answered"] is True
    assert "PKR 30.00" in data["answer"]
    assert "metrics.net_revenue" in data["evidence"]


def test_ask_nexus_allows_viewer_to_ask_questions(
    client,
    monkeypatch,
):
    admin_headers, organization_id = create_api_user(client)

    analysis_id = create_saved_analysis_for_ask_nexus(
        client,
        admin_headers,
        monkeypatch,
    )

    viewer_headers = create_user_for_existing_org(
        client,
        organization_id,
        role="viewer",
    )

    response = client.post(
        f"/api/v1/ask-nexus/{analysis_id}/ask",
        headers=viewer_headers,
        json={"question": "What was my net revenue?"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["answered"] is True


def test_ask_nexus_rejects_unauthenticated_request(
    client,
    monkeypatch,
):
    headers, _ = create_api_user(client)

    analysis_id = create_saved_analysis_for_ask_nexus(
        client,
        headers,
        monkeypatch,
    )

    response = client.post(
        f"/api/v1/ask-nexus/{analysis_id}/ask",
        json={"question": "What was my net revenue?"},
    )

    assert response.status_code == 401


def test_ask_nexus_enforces_organization_isolation(
    client,
    monkeypatch,
):
    first_headers, _ = create_api_user(client)

    analysis_id = create_saved_analysis_for_ask_nexus(
        client,
        first_headers,
        monkeypatch,
    )

    second_headers, _ = create_api_user(client)

    response = client.post(
        f"/api/v1/ask-nexus/{analysis_id}/ask",
        headers=second_headers,
        json={"question": "What was my net revenue?"},
    )

    assert response.status_code == 404


def test_ask_nexus_does_not_invent_unsupported_answers(
    client,
    monkeypatch,
):
    headers, _ = create_api_user(client)

    analysis_id = create_saved_analysis_for_ask_nexus(
        client,
        headers,
        monkeypatch,
    )

    response = client.post(
        f"/api/v1/ask-nexus/{analysis_id}/ask",
        headers=headers,
        json={"question": "Will my business double its revenue next year?"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["answered"] is False
    assert "cannot answer" in data["answer"].lower()
    assert data["evidence"] == []


def test_ask_nexus_reports_unavailable_product_profitability(
    client,
    monkeypatch,
):
    headers, _ = create_api_user(client)

    analysis_id = create_saved_analysis_for_ask_nexus(
        client,
        headers,
        monkeypatch,
    )

    response = client.post(
        f"/api/v1/ask-nexus/{analysis_id}/ask",
        headers=headers,
        json={"question": "Which product was most profitable?"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["answered"] is False
    assert "unavailable" in data["answer"].lower()


def test_ask_nexus_validates_question_length(client, monkeypatch):
    headers, _ = create_api_user(client)

    analysis_id = create_saved_analysis_for_ask_nexus(
        client,
        headers,
        monkeypatch,
    )

    response = client.post(
        f"/api/v1/ask-nexus/{analysis_id}/ask",
        headers=headers,
        json={"question": "A" * 501},
    )

    assert response.status_code == 422

# --------------------------------------------------
# ASK NEXUS: QUESTION UNDERSTANDING AND SALES TRENDS
# --------------------------------------------------

def test_ask_nexus_answers_monthly_sales_trend_from_saved_values():
    from backend.app.services.ask_nexus import answer_question

    result = get_mock_analysis()
    result["sales_growth"] = {
        "currency": "PKR",
        "daily_revenue": [],
        "monthly_revenue": [
            {
                "month": "2025-01-01",
                "net_revenue": 1000.0,
                "previous_month_revenue": None,
                "revenue_change": None,
                "growth_percentage": None,
            },
            {
                "month": "2025-02-01",
                "net_revenue": 1200.0,
                "previous_month_revenue": 1000.0,
                "revenue_change": 200.0,
                "growth_percentage": 20.0,
            },
        ],
        "best_performing_month": {
            "month": "2025-02-01",
            "net_revenue": 1200.0,
        },
    }

    response = answer_question(
        "How did sales change over time?",
        result,
    )

    assert response["answered"] is True
    assert "January 2025" in response["answer"]
    assert "February 2025" in response["answer"]
    assert "PKR 1,200.00" in response["answer"]
    assert "20.00%" in response["answer"]
    assert "sales_growth.monthly_revenue.growth_percentage" in (
        response["evidence"]
    )


def test_ask_nexus_does_not_guess_ambiguous_business_earnings():
    from backend.app.services.ask_nexus import answer_question

    response = answer_question(
        "How much money did my business make?",
        get_mock_analysis(),
    )

    assert response["answered"] is False
    assert "net revenue or gross profit" in response["answer"].lower()
    assert response["evidence"] == []


def test_ask_nexus_accepts_common_net_revenue_wording():
    from backend.app.services.ask_nexus import answer_question

    response = answer_question(
        "What was my total revenue?",
        get_mock_analysis(),
    )

    assert response["answered"] is True
    assert "PKR 30.00" in response["answer"]
    assert "metrics.net_revenue" in response["evidence"]


def test_ask_nexus_rejects_whitespace_only_question(client, monkeypatch):
    headers, _ = create_api_user(client)

    analysis_id = create_saved_analysis_for_ask_nexus(
        client,
        headers,
        monkeypatch,
    )

    response = client.post(
        f"/api/v1/ask-nexus/{analysis_id}/ask",
        headers=headers,
        json={"question": "   "},
    )

    assert response.status_code == 422



# --------------------------------------------------
# ASK NEXUS: PROFITABILITY AND BEST-MONTH REGRESSION TESTS
# --------------------------------------------------

def make_profitability_record(
    *,
    product_id="P001",
    product_name="Tea",
    gross_profit=100.0,
):
    return {
        "product_id": product_id,
        "product_name": product_name,
        "currency": "PKR",
        "sales_line_count": 1,
        "return_line_count": 0,
        "quantity_sold": 2.0,
        "quantity_returned": 0.0,
        "sales_gross": 200.0,
        "sales_discount": 0.0,
        "sales_revenue": 200.0,
        "gross_returns": 0.0,
        "return_discount": 0.0,
        "net_returns": 0.0,
        "net_revenue": 200.0,
        "sales_cogs": 100.0,
        "restocked_return_cost": 0.0,
        "net_cogs": 100.0,
        "gross_profit": gross_profit,
        "gross_profit_margin_percentage": 50.0,
    }


def test_ask_nexus_returns_product_with_highest_gross_profit():
    from backend.app.services.ask_nexus import answer_question

    result = get_mock_analysis()
    result["product_profitability"] = [
        make_profitability_record(
            product_id="P001",
            product_name="Tea",
            gross_profit=100.0,
        ),
        make_profitability_record(
            product_id="P002",
            product_name="Rice",
            gross_profit=250.0,
        ),
    ]

    response = answer_question(
        "Which product generated the highest gross profit?",
        result,
    )

    assert response["answered"] is True
    assert "Rice" in response["answer"]
    assert "PKR 250.00" in response["answer"]
    assert "product_profitability[P002].gross_profit" in response["evidence"]


def test_ask_nexus_returns_category_with_highest_gross_profit():
    from backend.app.services.ask_nexus import answer_question

    result = get_mock_analysis()
    result["category_profitability"] = [
        {
            "category": "Beverages",
            "currency": "PKR",
            "sales_line_count": 1,
            "return_line_count": 0,
            "quantity_sold": 2.0,
            "quantity_returned": 0.0,
            "sales_gross": 200.0,
            "sales_discount": 0.0,
            "sales_revenue": 200.0,
            "gross_returns": 0.0,
            "return_discount": 0.0,
            "net_returns": 0.0,
            "net_revenue": 200.0,
            "sales_cogs": 100.0,
            "restocked_return_cost": 0.0,
            "net_cogs": 100.0,
            "gross_profit": 100.0,
            "gross_profit_margin_percentage": 50.0,
        },
        {
            "category": "Electronics",
            "currency": "PKR",
            "sales_line_count": 1,
            "return_line_count": 0,
            "quantity_sold": 1.0,
            "quantity_returned": 0.0,
            "sales_gross": 500.0,
            "sales_discount": 0.0,
            "sales_revenue": 500.0,
            "gross_returns": 0.0,
            "return_discount": 0.0,
            "net_returns": 0.0,
            "net_revenue": 500.0,
            "sales_cogs": 200.0,
            "restocked_return_cost": 0.0,
            "net_cogs": 200.0,
            "gross_profit": 300.0,
            "gross_profit_margin_percentage": 60.0,
        },
    ]

    response = answer_question(
        "Which category generated the highest gross profit?",
        result,
    )

    assert response["answered"] is True
    assert "Electronics" in response["answer"]
    assert "PKR 300.00" in response["answer"]
    assert "category_profitability[Electronics].gross_profit" in (
        response["evidence"]
    )


def test_ask_nexus_still_returns_total_gross_profit():
    from backend.app.services.ask_nexus import answer_question

    response = answer_question(
        "What was the gross profit?",
        get_mock_analysis(),
    )

    assert response["answered"] is True
    assert "PKR 30.00" in response["answer"]
    assert "metrics.gross_profit" in response["evidence"]


def test_ask_nexus_answers_month_with_highest_revenue():
    from backend.app.services.ask_nexus import answer_question

    result = get_mock_analysis()
    result["sales_growth"] = {
        "currency": "PKR",
        "daily_revenue": [],
        "monthly_revenue": [],
        "best_performing_month": {
            "month": "2025-02-01",
            "net_revenue": 1200.0,
        },
    }

    response = answer_question(
        "Which month had the highest revenue?",
        result,
    )

    assert response["answered"] is True
    assert "February 2025" in response["answer"]
    assert "PKR 1,200.00" in response["answer"]
    assert "sales_growth.best_performing_month" in response["evidence"]


# --------------------------------------------------
# ASK NEXUS: NET REVENUE RANKING AND MARGIN REGRESSIONS
# --------------------------------------------------

def test_ask_nexus_answers_gross_profit_margin():
    from backend.app.services.ask_nexus import answer_question

    result = get_mock_analysis()
    result["metrics"]["profit_margin_percentage"] = 27.49

    response = answer_question(
        "What was the gross profit margin?",
        result,
    )

    assert response["answered"] is True
    assert "27.49%" in response["answer"]
    assert "metrics.profit_margin_percentage" in response["evidence"]
    assert "metrics.gross_profit" not in response["evidence"]


def test_ask_nexus_returns_product_with_highest_net_revenue():
    from backend.app.services.ask_nexus import answer_question

    result = get_mock_analysis()
    result["insights"] = [
        {
            "type": "top_product",
            "title": "Top product by net revenue",
            "message": (
                "Smartphone generated the highest net revenue "
                "among product name values: PKR 28,836,881.47."
            ),
            "value": 28836881.47,
            "evidence": {
                "group_column": "Product_Name",
                "group_value": "Smartphone",
                "net_revenue": 28836881.47,
                "currency": "PKR",
                "ranking_basis": "net_revenue",
            },
        }
    ]

    response = answer_question(
        "Which product generated the highest net revenue?",
        result,
    )

    assert response["answered"] is True
    assert "Smartphone" in response["answer"]
    assert "PKR 28,836,881.47" in response["answer"]
    assert "insights.top_product" in response["evidence"]
    assert "metrics.net_revenue" not in response["evidence"]


def test_ask_nexus_returns_category_with_highest_net_revenue():
    from backend.app.services.ask_nexus import answer_question

    result = get_mock_analysis()
    result["insights"] = [
        {
            "type": "top_category",
            "title": "Top category by net revenue",
            "message": (
                "Electronics generated the highest net revenue "
                "among category values: PKR 39,995,118.83."
            ),
            "value": 39995118.83,
            "evidence": {
                "group_column": "Category",
                "group_value": "Electronics",
                "net_revenue": 39995118.83,
                "currency": "PKR",
                "ranking_basis": "net_revenue",
            },
        }
    ]

    response = answer_question(
        "Which category generated the highest net revenue?",
        result,
    )

    assert response["answered"] is True
    assert "Electronics" in response["answer"]
    assert "PKR 39,995,118.83" in response["answer"]
    assert "insights.top_category" in response["evidence"]
    assert "metrics.net_revenue" not in response["evidence"]


def test_ask_nexus_returns_region_with_highest_net_revenue():
    from backend.app.services.ask_nexus import answer_question

    result = get_mock_analysis()
    result["insights"] = [
        {
            "type": "top_region",
            "title": "Top region by net revenue",
            "message": (
                "Karachi generated the highest net revenue "
                "among region values: PKR 22,027,823.33."
            ),
            "value": 22027823.33,
            "evidence": {
                "group_column": "Region",
                "group_value": "Karachi",
                "net_revenue": 22027823.33,
                "currency": "PKR",
                "ranking_basis": "net_revenue",
            },
        }
    ]

    response = answer_question(
        "Which region generated the highest net revenue?",
        result,
    )

    assert response["answered"] is True
    assert "Karachi" in response["answer"]
    assert "PKR 22,027,823.33" in response["answer"]
    assert "insights.top_region" in response["evidence"]
    assert "metrics.net_revenue" not in response["evidence"]


# --------------------------------------------------
# ASK NEXUS: PROFIT WORDING AND LOSS-MAKING PRODUCTS
# --------------------------------------------------

def test_ask_nexus_answers_category_that_generated_the_most_profit():
    from backend.app.services.ask_nexus import answer_question

    result = get_mock_analysis()
    result["category_profitability"] = [
        {
            "category": "Electronics",
            "currency": "PKR",
            "sales_line_count": 1,
            "return_line_count": 0,
            "quantity_sold": 1.0,
            "quantity_returned": 0.0,
            "sales_gross": 500.0,
            "sales_discount": 0.0,
            "sales_revenue": 500.0,
            "gross_returns": 0.0,
            "return_discount": 0.0,
            "net_returns": 0.0,
            "net_revenue": 500.0,
            "sales_cogs": 200.0,
            "restocked_return_cost": 0.0,
            "net_cogs": 200.0,
            "gross_profit": 300.0,
            "gross_profit_margin_percentage": 60.0,
        },
    ]

    response = answer_question(
        "Which category generated the most profit?",
        result,
    )

    assert response["answered"] is True
    assert "Electronics" in response["answer"]
    assert "PKR 300.00" in response["answer"]
    assert (
        "category_profitability[Electronics].gross_profit"
        in response["evidence"]
    )


def test_ask_nexus_answers_whether_there_are_loss_making_products():
    from backend.app.services.ask_nexus import answer_question

    result = get_mock_analysis()
    result["insights"] = [
        {
            "type": "loss_making_products",
            "title": "Loss-making products",
            "message": "1 product has negative gross profit.",
            "value": 1.0,
            "evidence": {
                "entities": [
                    {
                        "product_id": "P001",
                        "product_name": "Product A",
                        "gross_profit": -50.0,
                        "currency": "PKR",
                    }
                ],
            },
            "recommendation": "Review the product's costs and pricing.",
        },
    ]

    response = answer_question(
        "Are there any loss-making products?",
        result,
    )

    assert response["answered"] is True
    assert "1 product has negative gross profit." in response["answer"]
    assert "insights.loss_making_products" in response["evidence"]

def test_ask_nexus_understands_product_profitability_contribution():
    from backend.app.services.ask_nexus import answer_question

    result = get_mock_analysis()
    result["product_profitability"] = [
        make_profitability_record(
            product_id="P001",
            product_name="Tea",
            gross_profit=100.0,
        ),
        make_profitability_record(
            product_id="P002",
            product_name="Smartphone",
            gross_profit=250.0,
        ),
    ]

    response = answer_question(
        "Which product contributed the most to our profitability?",
        result,
    )

    assert response["answered"] is True
    assert "Smartphone" in response["answer"]
    assert "PKR 250.00" in response["answer"]
    assert (
        "product_profitability[P002].gross_profit"
        in response["evidence"]
    )



def test_ask_nexus_returns_category_with_lowest_gross_profit():
    from backend.app.services.ask_nexus import answer_question

    def make_category_record(category, gross_profit):
        record = make_profitability_record(
            product_name=category,
            gross_profit=gross_profit,
        )
        record.pop("product_id")
        record.pop("product_name")
        record["category"] = category
        return record

    result = get_mock_analysis()
    result["category_profitability"] = [
        make_category_record("Electronics", 300.0),
        make_category_record("Beverages", 75.0),
        make_category_record("Home Appliances", 180.0),
    ]

    response = answer_question(
        "Which category is least profitable?",
        result,
    )

    assert response["answered"] is True
    assert "Beverages" in response["answer"]
    assert "PKR 75.00" in response["answer"]
    assert (
        "category_profitability[Beverages].gross_profit"
        in response["evidence"]
    )


# --------------------------------------------------
# ASK NEXUS: ORDER COUNT VS ORDER VALUE
# --------------------------------------------------

def test_ask_nexus_rejects_total_order_value_as_order_count():
    from backend.app.services.ask_nexus import answer_question

    response = answer_question(
        "What was the total order value?",
        get_mock_analysis(),
    )

    assert response["answered"] is False
    assert "Total orders:" not in response["answer"]
    assert response["evidence"] == []


def test_ask_nexus_rejects_total_order_amount_as_order_count():
    from backend.app.services.ask_nexus import answer_question

    response = answer_question(
        "What was the total order amount?",
        get_mock_analysis(),
    )

    assert response["answered"] is False
    assert "Total orders:" not in response["answer"]
    assert response["evidence"] == []


def test_ask_nexus_still_answers_total_order_count():
    from backend.app.services.ask_nexus import answer_question

    response = answer_question(
        "What was the total number of orders?",
        get_mock_analysis(),
    )

    assert response["answered"] is True
    assert "Total orders: 2" in response["answer"]
    assert "metrics.total_orders" in response["evidence"]


# --------------------------------------------------
# REPORT AVAILABILITY: MISSING DATA QUALITY
# --------------------------------------------------

def test_analysis_history_marks_missing_data_quality_report_unavailable(
    client,
    monkeypatch,
):
    """History list and detail must agree with report availability."""

    headers, _ = create_api_user(client)

    analysis_id = create_saved_analysis_for_ask_nexus(
        client,
        headers,
        monkeypatch,
    )

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        analysis = (
            db.query(AnalysisRun)
            .filter(AnalysisRun.analysis_id == analysis_id)
            .first()
        )

        assert analysis is not None

        updated_result = dict(analysis.result)
        updated_result["data_quality"] = None

        analysis.result = updated_result
        db.commit()

    expected_reason = (
        "Saved analysis is missing its data quality report. "
        "Please run the analysis again."
    )

    history_response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=headers,
    )

    assert history_response.status_code == 200, history_response.text

    history_items = history_response.json()["data"]["analyses"]

    history_item = next(
        item
        for item in history_items
        if item["analysis_id"] == analysis_id
    )

    assert history_item["report_available"] is False
    assert history_item["report_unavailable_reason"] == expected_reason

    detail_response = client.get(
        f"/api/v1/datasets/analysis-history/{analysis_id}",
        headers=headers,
    )

    assert detail_response.status_code == 200, detail_response.text

    detail_item = detail_response.json()["data"]["analysis"]

    assert detail_item["report_available"] is False
    assert detail_item["report_unavailable_reason"] == expected_reason