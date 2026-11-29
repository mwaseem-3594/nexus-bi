
from pathlib import Path

import pandas as pd
import pytest

from backend.app.services.insights import analyze_sales_insights


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_FILE = (
    PROJECT_ROOT
    / "sample_data"
    / "nexus_bi_retail_test_foundation"
    / "retail_sales_clean.csv"
)


def load_clean_data():
    return pd.read_csv(DATA_FILE)


def test_five_business_insights_are_generated():
    df = load_clean_data()

    insights = analyze_sales_insights(df)

    assert len(insights) == 5

    insight_types = {item["type"] for item in insights}

    assert insight_types == {
        "top_product",
        "top_category",
        "top_region",
        "return_rate",
        "discount_rate",
    }


def test_top_product_matches_expected_result():
    df = load_clean_data()

    insights = analyze_sales_insights(df)
    top_product = next(
        item for item in insights
        if item["type"] == "top_product"
    )

    assert "Smartphone" in top_product["message"]
    assert top_product["value"] == pytest.approx(
        28836881.47, abs=0.01
    )


def test_top_category_matches_expected_result():
    df = load_clean_data()

    insights = analyze_sales_insights(df)
    top_category = next(
        item for item in insights
        if item["type"] == "top_category"
    )

    assert "Electronics" in top_category["message"]
    assert top_category["value"] == pytest.approx(
        39995118.83, abs=0.01
    )


def test_top_region_matches_expected_result():
    df = load_clean_data()

    insights = analyze_sales_insights(df)
    top_region = next(
        item for item in insights
        if item["type"] == "top_region"
    )

    assert "Karachi" in top_region["message"]
    assert top_region["value"] == pytest.approx(
        22027823.33, abs=0.01
    )


def test_return_and_discount_rates():
    df = load_clean_data()

    insights = analyze_sales_insights(df)

    return_rate = next(
        item["value"] for item in insights
        if item["type"] == "return_rate"
    )

    discount_rate = next(
        item["value"] for item in insights
        if item["type"] == "discount_rate"
    )

    assert return_rate == pytest.approx(3.81, abs=0.01)
    assert discount_rate == pytest.approx(6.55, abs=0.01)


def test_empty_dataset_is_rejected():
    df = load_clean_data().iloc[0:0]

    with pytest.raises(ValueError, match="Dataset is empty"):
        analyze_sales_insights(df)


def test_missing_column_is_rejected():
    df = load_clean_data().drop(columns=["Product_Name"])

    with pytest.raises(ValueError, match="Missing required columns"):
        analyze_sales_insights(df)


def test_insights_do_not_modify_original_dataframe():
    df = load_clean_data()
    original_columns = list(df.columns)
    original_shape = df.shape

    analyze_sales_insights(df)

    assert list(df.columns) == original_columns
    assert df.shape == original_shape
