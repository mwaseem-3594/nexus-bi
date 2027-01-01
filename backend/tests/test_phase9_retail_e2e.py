import json
from decimal import Decimal
from pathlib import Path

from test_analysis_history import create_api_user


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DIR = (
    PROJECT_ROOT
    / "sample_data"
    / "nexus_bi_retail_test_foundation"
)


def test_clean_retail_dataset_full_api_workflow(client):
    """Exercise real retail upload, stored analysis, history and reports."""

    csv_path = SAMPLE_DIR / "retail_sales_clean.csv"
    expected_path = SAMPLE_DIR / "expected_metrics.json"

    assert csv_path.is_file()
    assert expected_path.is_file()

    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    headers, _ = create_api_user(client, role="admin")

    # 1. Upload the real benchmark CSV.
    with csv_path.open("rb") as csv_file:
        upload_response = client.post(
            "/api/v1/datasets/upload",
            headers=headers,
            files={
                "file": (
                    "retail_sales_clean.csv",
                    csv_file,
                    "text/csv",
                )
            },
        )

    assert upload_response.status_code == 200, upload_response.text

    upload_data = upload_response.json()["data"]
    dataset_id = upload_data["dataset_id"]

    assert upload_data["filename"] == "retail_sales_clean.csv"
    assert upload_data["file_size_bytes"] > 0

    # 2. Analyze the stored dataset using the real analytics pipeline.
    analysis_response = client.post(
        f"/api/v1/datasets/{dataset_id}/analyze",
        headers=headers,
    )

    assert analysis_response.status_code == 200, analysis_response.text

    analysis_data = analysis_response.json()

    assert analysis_data["status"] == "success"
    assert analysis_data["dataset_id"] == dataset_id
    assert analysis_data["file_name"] == "retail_sales_clean.csv"
    assert analysis_data["profile"]["row_count"] == (
        expected["row_counts"]["total_transaction_lines"]
    )
    assert analysis_data["validation"]["status"] == "passed"

    # 3. Verify core financial results against the benchmark.
    metrics = analysis_data["metrics"]

    expected_financials = expected["financial_metrics"]

    for field in (
        "sales_gross",
        "sales_discount",
        "net_revenue",
        "net_cogs",
        "gross_profit",
    ):
        actual = Decimal(str(metrics[field])).quantize(Decimal("0.01"))
        reference = Decimal(expected_financials[field]).quantize(
            Decimal("0.01")
        )
        assert actual == reference, (
            f"{field}: expected {reference}, got {actual}"
        )

    actual_margin = Decimal(
        str(metrics["profit_margin_percentage"])
    ).quantize(Decimal("0.0001"))
    expected_margin = Decimal(
        expected_financials["profit_margin_percent"]
    ).quantize(Decimal("0.0001"))

    assert actual_margin == expected_margin

    # 4. Verify the analysis is saved in dataset-filtered history.
    history_response = client.get(
        "/api/v1/datasets/analysis-history",
        headers=headers,
        params={"dataset_id": dataset_id},
    )

    assert history_response.status_code == 200, history_response.text

    history_data = history_response.json()["data"]
    assert history_data["total_analyses"] == 1

    history_item = history_data["analyses"][0]
    analysis_id = history_item["analysis_id"]

    assert history_item["dataset_id"] == dataset_id
    assert history_item["source_filename"] == "retail_sales_clean.csv"
    assert history_item["status"] == "success"
    assert history_item["report_available"] is True

    # 5. Verify the full saved analysis can be retrieved.
    detail_response = client.get(
        f"/api/v1/datasets/analysis-history/{analysis_id}",
        headers=headers,
    )

    assert detail_response.status_code == 200, detail_response.text

    detail = detail_response.json()["data"]["analysis"]
    assert detail["analysis_id"] == analysis_id
    assert detail["dataset_id"] == dataset_id
    assert detail["result"]["metrics"]["net_revenue"] == (
        analysis_data["metrics"]["net_revenue"]
    )

    # 6. Generate and validate the JSON business performance report.
    report_response = client.get(
        f"/api/v1/reports/{analysis_id}",
        headers=headers,
    )

    assert report_response.status_code == 200, report_response.text

    report = report_response.json()
    assert report["status"] == "success"
    assert report["analysis_id"] == analysis_id
    assert report["source_filename"] == "retail_sales_clean.csv"
    assert report["executive_summary"]["net_revenue"] == float(
        expected_financials["net_revenue"]
    )
    assert report["executive_summary"]["gross_profit"] == float(
        expected_financials["gross_profit"]
    )
    assert report["revenue_profit_performance"]["currency"] == "PKR"

    # 7. Generate and validate the PDF report.
    pdf_response = client.get(
        f"/api/v1/reports/{analysis_id}/pdf",
        headers=headers,
    )

    assert pdf_response.status_code == 200, pdf_response.text
    assert pdf_response.headers["content-type"].startswith(
        "application/pdf"
    )
    assert pdf_response.content.startswith(b"%PDF-")
    assert "retail_sales_clean-business-performance-report.pdf" in (
        pdf_response.headers["content-disposition"]
    )
