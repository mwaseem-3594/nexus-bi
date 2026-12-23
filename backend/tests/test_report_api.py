from backend.app.models import AnalysisRun

from test_analysis_history import (
    analyze_temporary_file,
    create_api_user,
    create_user_for_existing_org,
)


def create_report_analysis(client, monkeypatch):
    """Create a successful analysis and return its ID and credentials."""

    headers, organization_id = create_api_user(client)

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

    assert history_response.status_code == 200

    analysis_id = history_response.json()["data"]["analyses"][0][
        "analysis_id"
    ]

    return headers, organization_id, analysis_id


def update_saved_analysis(client, analysis_id, **updates):
    """Update a saved analysis record for a specific test case."""

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        analysis = (
            db.query(AnalysisRun)
            .filter(AnalysisRun.analysis_id == analysis_id)
            .first()
        )

        assert analysis is not None

        for field, value in updates.items():
            setattr(analysis, field, value)

        db.commit()


def test_authenticated_user_can_get_json_business_report(
    client,
    monkeypatch,
):
    headers, _, analysis_id = create_report_analysis(
        client,
        monkeypatch,
    )

    response = client.get(
        f"/api/v1/reports/{analysis_id}",
        headers=headers,
    )

    assert response.status_code == 200

    report = response.json()

    assert report["status"] == "success"
    assert report["report_type"] == "business_performance"
    assert report["analysis_id"] == analysis_id
    assert report["source_filename"] == "sample.csv"

    assert report["executive_summary"]["total_orders"] == 2
    assert report["executive_summary"]["net_revenue"] == 30.0
    assert report["executive_summary"]["gross_profit"] == 30.0

    assert report["revenue_profit_performance"]["currency"] == "PKR"
    assert report["revenue_profit_performance"]["net_revenue"] == 30.0

    assert report["sales_order_metrics"]["total_orders"] == 2
    assert report["data_quality"]["status"] == "passed"


def test_viewer_can_get_json_business_report(
    client,
    monkeypatch,
):
    _, organization_id, analysis_id = create_report_analysis(
        client,
        monkeypatch,
    )

    viewer_headers = create_user_for_existing_org(
        client,
        organization_id,
        role="viewer",
    )

    response = client.get(
        f"/api/v1/reports/{analysis_id}",
        headers=viewer_headers,
    )

    assert response.status_code == 200
    assert response.json()["analysis_id"] == analysis_id


def test_another_organization_cannot_get_json_business_report(
    client,
    monkeypatch,
):
    _, _, analysis_id = create_report_analysis(
        client,
        monkeypatch,
    )

    other_headers, _ = create_api_user(client)

    response = client.get(
        f"/api/v1/reports/{analysis_id}",
        headers=other_headers,
    )

    assert response.status_code == 404


def test_unauthenticated_user_cannot_get_json_business_report(client):
    response = client.get(
        "/api/v1/reports/invalid-analysis-id",
    )

    assert response.status_code == 401


def test_json_report_rejects_failed_analysis(
    client,
    monkeypatch,
):
    headers, _, analysis_id = create_report_analysis(
        client,
        monkeypatch,
    )

    update_saved_analysis(
        client,
        analysis_id,
        status="failed",
    )

    response = client.get(
        f"/api/v1/reports/{analysis_id}",
        headers=headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["message"] == (
        "Cannot generate a report from a failed analysis."
    )


def test_json_report_rejects_missing_saved_result(
    client,
    monkeypatch,
):
    headers, _, analysis_id = create_report_analysis(
        client,
        monkeypatch,
    )

    update_saved_analysis(
        client,
        analysis_id,
        result=None,
    )

    response = client.get(
        f"/api/v1/reports/{analysis_id}",
        headers=headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["message"] == (
        "Saved analysis result is not available."
    )


def test_json_report_rejects_non_retail_analysis(
    client,
    monkeypatch,
):
    headers, _, analysis_id = create_report_analysis(
        client,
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
        updated_result["metrics"] = None

        analysis.result = updated_result
        db.commit()

    response = client.get(
        f"/api/v1/reports/{analysis_id}",
        headers=headers,
    )

    assert response.status_code == 422
    assert "retail-compatible" in response.json()["error"]["message"]


def test_json_report_handles_invalid_saved_analysis(
    client,
    monkeypatch,
):
    headers, _, analysis_id = create_report_analysis(
        client,
        monkeypatch,
    )

    update_saved_analysis(
        client,
        analysis_id,
        result={"status": "success"},
    )

    response = client.get(
        f"/api/v1/reports/{analysis_id}",
        headers=headers,
    )

    assert response.status_code == 500
    assert response.json()["error"]["message"] == (
        "Saved analysis data is invalid. Report could not be generated."
    )


def test_json_report_rejects_missing_data_quality(
    client,
    monkeypatch,
):
    headers, _, analysis_id = create_report_analysis(
        client,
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

    response = client.get(
        f"/api/v1/reports/{analysis_id}",
        headers=headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["message"] == (
        "Saved analysis is missing its data quality report. "
        "Please run the analysis again."
    )
