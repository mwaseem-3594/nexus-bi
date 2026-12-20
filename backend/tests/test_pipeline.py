
from pathlib import Path

import pandas as pd
import pytest

from backend.app.services.pipeline import analyzer as pipeline_analyzer

from backend.app.services.pipeline import (
    analyze_dataframe,
    analyze_file,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_FOLDER = (
    PROJECT_ROOT
    / "sample_data"
    / "nexus_bi_retail_test_foundation"
)


# --------------------------------------------------
# BASIC PIPELINE TESTS
# --------------------------------------------------

def test_clean_dataset_pipeline():
    file_path = DATA_FOLDER / "retail_sales_clean.csv"

    result = analyze_file(file_path)

    assert result["status"] == "success"
    assert result["profile"]["row_count"] == 5000
    assert result["validation"]["status"] == "passed"
    assert result["metrics"]["net_revenue"] == 76338445.72
    assert len(result["insights"]) == 11


def test_messy_dataset_stops_pipeline():
    file_path = DATA_FOLDER / "retail_sales_messy.csv"

    result = analyze_file(file_path)

    assert result["status"] == "failed"
    assert result["validation"]["status"] == "failed"
    assert result["metrics"] is None
    assert result["insights"] is None


def test_pipeline_accepts_dataframe():
    file_path = DATA_FOLDER / "retail_sales_clean.csv"
    dataframe = pd.read_csv(file_path)

    result = analyze_dataframe(dataframe)

    assert result["status"] == "success"
    assert result["metrics"]["gross_profit"] == 20986222.73


def test_pipeline_rejects_invalid_input():
    with pytest.raises(TypeError):
        analyze_dataframe("not a dataframe")


def test_file_pipeline_records_filename():
    file_path = DATA_FOLDER / "retail_sales_clean.csv"

    result = analyze_file(file_path)

    assert result["file_name"] == "retail_sales_clean.csv"


# --------------------------------------------------
# PIPELINE ERROR HANDLING TESTS
# --------------------------------------------------

@pytest.fixture
def valid_dataframe():
    """Create a small DataFrame for pipeline tests."""

    return pd.DataFrame({
        "date": pd.to_datetime([
            "2026-01-01",
            "2026-01-02",
            "2026-02-01",
            "2026-02-02",
        ]),
        "product": ["Tea", "Coffee", "Tea", "Coffee"],
        "category": ["Drinks", "Drinks", "Drinks", "Drinks"],
        "quantity": [10, 20, 15, 25],
        "unit_price": [100, 150, 100, 150],
        "unit_cost": [60, 90, 60, 90],
    })


@pytest.mark.parametrize(
    ("function_name", "error_message", "expected_message"),
    [
        (
            "calculate_sales_metrics",
            "Metrics error",
            "Financial metrics calculation failed: Metrics error",
        ),
        (
            "calculate_product_profitability",
            "Product error",
            "Product profitability calculation failed: Product error",
        ),
        (
            "calculate_category_profitability",
            "Category error",
            "Category profitability calculation failed: Category error",
        ),
        (
            "calculate_sales_growth",
            "Growth error",
            "Sales growth calculation failed: Growth error",
        ),
        (
            "analyze_sales_insights",
            "Insights error",
            "Business insights generation failed: Insights error",
        ),
    ],
)
@pytest.mark.parametrize(
    "exception_class",
    [ValueError, TypeError],
)
def test_pipeline_handles_analysis_errors(
    valid_dataframe,
    monkeypatch,
    function_name,
    error_message,
    expected_message,
    exception_class,
):
    """Test error handling for every analysis stage."""

    # Mock profiling.
    monkeypatch.setattr(
        pipeline_analyzer,
        "profile_dataset",
        lambda dataframe: {"row_count": len(dataframe)},
    )
    # Treat this simplified test dataframe as retail-compatible.
    # Retail validation is mocked below.
    monkeypatch.setattr(
      pipeline_analyzer,
      "REQUIRED_COLUMNS",
      set(valid_dataframe.columns),
    )

    # Mock successful validation.
    monkeypatch.setattr(
        pipeline_analyzer,
        "validate_dataset",
        lambda dataframe: {"status": "passed"},
    )

    # Mock all calculation stages with successful results.
    # This allows the pipeline to reach the selected stage.
    successful_functions = [
        "calculate_sales_metrics",
        "calculate_product_profitability",
        "calculate_category_profitability",
        "calculate_sales_growth",
        "analyze_sales_insights",
    ]

    for name in successful_functions:
        monkeypatch.setattr(
            pipeline_analyzer,
            name,
            lambda *args, **kwargs: {},
        )

    # Replace only the selected stage with an error.
    def raise_error(*args, **kwargs):
        raise exception_class(error_message)

    monkeypatch.setattr(
        pipeline_analyzer,
        function_name,
        raise_error,
    )

    result = analyze_dataframe(valid_dataframe)

    assert result["status"] == "failed"
    assert result["message"] == expected_message
    assert result["profile"] is not None
    assert result["validation"]["status"] == "passed"
def test_pipeline_supports_non_retail_dataset():
    """Non-retail datasets should receive profiling and quality analysis."""

    dataframe = pd.DataFrame({
        "Age": [25, 30, 35],
        "Glucose": [90, 110, 100],
        "BMI": [22.5, 27.1, 24.3],
    })

    result = analyze_dataframe(dataframe)

    assert result["status"] == "success"
    assert result["validation"]["status"] == "not_applicable"

    assert result["profile"]["row_count"] == 3
    assert result["data_quality"]["status"] == "passed"

    assert result["metrics"] is None
    assert result["product_profitability"] is None
    assert result["category_profitability"] is None
    assert result["sales_growth"] is None
    assert result["insights"] is None


def test_pipeline_includes_data_quality_for_retail_dataset(
    valid_dataframe,
):
    """Retail datasets should also receive general quality analysis."""

    result = analyze_dataframe(valid_dataframe)

    assert result["data_quality"] is not None
    assert result["data_quality"]["row_count"] == len(valid_dataframe)