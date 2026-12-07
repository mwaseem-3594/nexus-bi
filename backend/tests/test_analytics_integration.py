
import json
from pathlib import Path

import pytest

from backend.app.services.pipeline import analyze_file


# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_FOLDER = (
    PROJECT_ROOT
    / "sample_data"
    / "nexus_bi_retail_test_foundation"
)

EXPECTED_METRICS_FILE = DATA_FOLDER / "expected_metrics.json"


# --------------------------------------------------
# LOAD INDEPENDENT REFERENCE VALUES
# --------------------------------------------------

with EXPECTED_METRICS_FILE.open("r", encoding="utf-8") as file:
    EXPECTED_DATA = json.load(file)

EXPECTED_FINANCIAL_METRICS = EXPECTED_DATA["financial_metrics"]


# --------------------------------------------------
# REFERENCE METRIC NAME MAPPING
# --------------------------------------------------

REFERENCE_TO_ACTUAL_METRIC = {
    "sales_gross": "sales_gross",
    "sales_discount": "sales_discount",
    "sales_revenue_after_discount": "sales_revenue",
    "gross_returns": "gross_returns",
    "return_discount": "return_discount",
    "net_returns_refund": "net_returns",
    "net_revenue": "net_revenue",
    "sales_cogs": "sales_cogs",
    "restocked_return_cost_reversal": "restocked_return_cost",
    "net_cogs": "net_cogs",
    "gross_profit": "gross_profit",
    "profit_margin_percent": "profit_margin_percentage",
}


# --------------------------------------------------
# TEST 1: COMPLETE CSV ANALYSIS
# --------------------------------------------------

def test_clean_csv_complete_analysis():

    file_path = DATA_FOLDER / "retail_sales_clean.csv"

    result = analyze_file(file_path)

    assert result["status"] == "success"
    assert result["file_name"] == "retail_sales_clean.csv"

    assert result["profile"]["row_count"] == 5000
    assert result["validation"]["status"] == "passed"

    assert result["metrics"] is not None
    assert result["product_profitability"] is not None
    assert len(result["product_profitability"]) > 0

    assert len(result["insights"]) == 11


# --------------------------------------------------
# TEST 2: COMPLETE EXCEL ANALYSIS
# --------------------------------------------------

def test_clean_excel_complete_analysis():

    file_path = DATA_FOLDER / "retail_sales_clean.xlsx"

    result = analyze_file(file_path)

    assert result["status"] == "success"
    assert result["file_name"] == "retail_sales_clean.xlsx"

    assert result["profile"]["row_count"] == 5000
    assert result["validation"]["status"] == "passed"

    assert result["metrics"] is not None
    assert result["product_profitability"] is not None
    assert len(result["product_profitability"]) > 0

    assert len(result["insights"]) == 11


# --------------------------------------------------
# TEST 3: FINANCIAL METRICS MATCH REFERENCE VALUES
# --------------------------------------------------

@pytest.mark.parametrize(
    "file_name",
    [
        "retail_sales_clean.csv",
        "retail_sales_clean.xlsx",
    ],
)
def test_financial_metrics_match_reference(file_name):

    file_path = DATA_FOLDER / file_name

    result = analyze_file(file_path)

    assert result["status"] == "success"

    actual_metrics = result["metrics"]

    assert actual_metrics["currency"] == EXPECTED_DATA["currency"]

    for reference_name, actual_name in REFERENCE_TO_ACTUAL_METRIC.items():

        expected_value = float(
            EXPECTED_FINANCIAL_METRICS[reference_name]
        )

        actual_value = actual_metrics[actual_name]

        tolerance = (
            0.0001
            if reference_name == "profit_margin_percent"
            else 0.01
        )

        assert actual_value == pytest.approx(
            expected_value,
            abs=tolerance,
        ), (
            f"{reference_name} mismatch. "
            f"Expected: {expected_value}, "
            f"Actual: {actual_value}"
        )


# --------------------------------------------------
# TEST 4: CSV AND EXCEL FINANCIAL CONSISTENCY
# --------------------------------------------------

def test_csv_and_excel_financial_consistency():

    csv_result = analyze_file(
        DATA_FOLDER / "retail_sales_clean.csv"
    )

    excel_result = analyze_file(
        DATA_FOLDER / "retail_sales_clean.xlsx"
    )

    assert csv_result["status"] == "success"
    assert excel_result["status"] == "success"

    csv_metrics = csv_result["metrics"]
    excel_metrics = excel_result["metrics"]

    assert csv_metrics.keys() == excel_metrics.keys()

    for actual_name in REFERENCE_TO_ACTUAL_METRIC.values():

        assert csv_metrics[actual_name] == pytest.approx(
            excel_metrics[actual_name],
            abs=0.01,
        ), f"CSV and Excel differ for {actual_name}"


# --------------------------------------------------
# TEST 5: MESSY CSV MUST STOP ANALYSIS
# --------------------------------------------------

def test_messy_csv_stops_analysis():

    result = analyze_file(
        DATA_FOLDER / "retail_sales_messy.csv"
    )

    assert result["status"] == "failed"
    assert result["validation"]["status"] == "failed"

    assert result["metrics"] is None
    assert result["product_profitability"] is None
    assert result["insights"] is None


# --------------------------------------------------
# TEST 6: MESSY EXCEL MUST STOP ANALYSIS
# --------------------------------------------------

def test_messy_excel_stops_analysis():

    result = analyze_file(
        DATA_FOLDER / "retail_sales_messy.xlsx"
    )

    assert result["status"] == "failed"
    assert result["validation"]["status"] == "failed"

    assert result["metrics"] is None
    assert result["product_profitability"] is None
    assert result["insights"] is None


# --------------------------------------------------
# TEST 7: CSV AND EXCEL PRODUCT PROFITABILITY
# --------------------------------------------------

def test_csv_and_excel_product_profitability_consistency():

    csv_result = analyze_file(
        DATA_FOLDER / "retail_sales_clean.csv"
    )

    excel_result = analyze_file(
        DATA_FOLDER / "retail_sales_clean.xlsx"
    )

    assert csv_result["status"] == "success"
    assert excel_result["status"] == "success"

    csv_products = {
        item["product_id"]: item
        for item in csv_result["product_profitability"]
    }

    excel_products = {
        item["product_id"]: item
        for item in excel_result["product_profitability"]
    }

    assert csv_products.keys() == excel_products.keys()

    numeric_fields = [
        "sales_line_count",
        "return_line_count",
        "quantity_sold",
        "quantity_returned",
        "sales_gross",
        "sales_discount",
        "sales_revenue",
        "gross_returns",
        "return_discount",
        "net_returns",
        "net_revenue",
        "sales_cogs",
        "restocked_return_cost",
        "net_cogs",
        "gross_profit",
        "gross_profit_margin_percentage",
    ]

    for product_id in csv_products:

        csv_product = csv_products[product_id]
        excel_product = excel_products[product_id]

        assert (
            csv_product["product_name"]
            == excel_product["product_name"]
        )

        for field in numeric_fields:

            csv_value = csv_product[field]
            excel_value = excel_product[field]

            if csv_value is None or excel_value is None:
                assert csv_value is excel_value

            else:
                assert csv_value == pytest.approx(
                    excel_value,
                    abs=0.01,
                ), (
                    f"Product {product_id}: "
                    f"{field} differs between CSV and Excel."
                )

