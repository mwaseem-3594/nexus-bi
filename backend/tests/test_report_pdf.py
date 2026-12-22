from backend.app.api.routes import analysis as analysis_routes
from backend.app.services.reports import pdf_generator

from test_analysis_history import (
    analyze_temporary_file,
    create_api_user,
    create_user_for_existing_org,
)

def test_percentage_uses_round_half_up():
    assert pdf_generator._percentage(14.975) == "14.98%"
    assert pdf_generator._percentage(14.9749) == "14.97%"
    assert pdf_generator._percentage(1234.5) == "1,234.50%"
    assert pdf_generator._percentage(None) == "N/A"


def test_authenticated_user_can_download_report_pdf(
    client,
    monkeypatch,
):
    headers, _ = create_api_user(client)

    analysis_response = analyze_temporary_file(
        client,
        headers,
        monkeypatch,
    )

    assert analysis_response.status_code == 200

    history_response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=headers,
    )

    analysis_id = history_response.json()["data"]["analyses"][0][
        "analysis_id"
    ]

    response = client.get(
        f"/api/v1/reports/{analysis_id}/pdf",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert response.content.startswith(b"%PDF-")
    assert ".pdf" in response.headers["content-disposition"]


def test_viewer_can_download_report_pdf(
    client,
    monkeypatch,
):
    admin_headers, organization_id = create_api_user(client)

    analysis_response = analyze_temporary_file(
        client,
        admin_headers,
        monkeypatch,
    )

    assert analysis_response.status_code == 200

    history_response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=admin_headers,
    )

    analysis_id = history_response.json()["data"]["analyses"][0][
        "analysis_id"
    ]

    viewer_headers = create_user_for_existing_org(
        client,
        organization_id,
        role="viewer",
    )

    response = client.get(
        f"/api/v1/reports/{analysis_id}/pdf",
        headers=viewer_headers,
    )

    assert response.status_code == 200
    assert response.content.startswith(b"%PDF-")


def test_another_organization_cannot_download_report_pdf(
    client,
    monkeypatch,
):
    first_headers, _ = create_api_user(client)

    analysis_response = analyze_temporary_file(
        client,
        first_headers,
        monkeypatch,
    )

    assert analysis_response.status_code == 200

    history_response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=first_headers,
    )

    analysis_id = history_response.json()["data"]["analyses"][0][
        "analysis_id"
    ]

    second_headers, _ = create_api_user(client)

    response = client.get(
        f"/api/v1/reports/{analysis_id}/pdf",
        headers=second_headers,
    )

    assert response.status_code == 404


def test_unauthenticated_user_cannot_download_report_pdf(client):
    response = client.get(
        "/api/v1/reports/invalid-analysis-id/pdf",
    )

    assert response.status_code == 401

def test_pdf_contains_correct_financial_performance_values(
    client,
    monkeypatch,
):
    headers, _ = create_api_user(client)

    analysis_response = analyze_temporary_file(
        client,
        headers,
        monkeypatch,
    )
    assert analysis_response.status_code == 200

    history_response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=headers,
    )

    analysis_id = history_response.json()["data"]["analyses"][0][
        "analysis_id"
    ]

    captured_rows = {}
    original_key_value_table = pdf_generator._key_value_table

    def capture_financial_rows(rows, styles, page_width):
        if rows and rows[0][0] == "Gross sales":
            captured_rows["financial"] = rows

        return original_key_value_table(rows, styles, page_width)

    monkeypatch.setattr(
        pdf_generator,
        "_key_value_table",
        capture_financial_rows,
    )

    response = client.get(
        f"/api/v1/reports/{analysis_id}/pdf",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.content.startswith(b"%PDF-")

    assert captured_rows["financial"] == [
        ("Gross sales", "PKR 30.00"),
        ("Less: sales discounts", "PKR 0.00"),
        ("Sales revenue after discounts", "PKR 30.00"),
        ("Gross returns", "PKR 0.00"),
        ("Less: return discounts", "PKR 0.00"),
        ("Net returns", "PKR 0.00"),
        ("Net revenue", "PKR 30.00"),
        ("Net cost of goods sold", "PKR 0.00"),
        ("Gross profit", "PKR 30.00"),
        ("Profit margin", "100.00%"),
        ("Return rate", "0.00%"),
        ("Discount rate", "0.00%"),
    ]