
from pathlib import Path

import pandas as pd
import pytest

from backend.app.services.insights import analyze_sales_insights


# ---------------------------------------------------------
# TEST DATASET PATH
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_FILE = (
    PROJECT_ROOT
    / "sample_data"
    / "nexus_bi_retail_test_foundation"
    / "retail_sales_clean.csv"
)


def load_clean_data():
    """Load the retail dataset used for business insight tests."""
    return pd.read_csv(DATA_FILE)


# ---------------------------------------------------------
# SMALL DATAFRAME FOR EDGE-CASE TESTS
# ---------------------------------------------------------

def make_test_dataframe():
    """
    Create a small dataset for testing individual scenarios.

    Sale A:
        Quantity = 2
        Unit price = 100
        Discount = 10
        Net revenue = 190

    Return A:
        Quantity = 1
        Unit price = 100
        Discount = 0
        Net revenue = -100

    Sale B:
        Quantity = 1
        Unit price = 150
        Discount = 0
        Net revenue = 150
    """

    return pd.DataFrame(
        {
            "Transaction_Type": [
                "Sale",
                "Return",
                "Sale",
            ],
            "Product_Name": [
                "Product A",
                "Product A",
                "Product B",
            ],
            "Category": [
                "Electronics",
                "Electronics",
                "Accessories",
            ],
            "Region": [
                "Karachi",
                "Karachi",
                "Lahore",
            ],
            "Quantity": [
                2,
                1,
                1,
            ],
            "Unit_Price": [
                100.0,
                100.0,
                150.0,
            ],
            "Discount_Amount": [
                10.0,
                0.0,
                0.0,
            ],
        }
    )


# ---------------------------------------------------------
# HELPER FUNCTION
# ---------------------------------------------------------

def get_insight(insights, insight_type):
    """Find an insight by its type."""
    for insight in insights:
        if insight["type"] == insight_type:
            return insight

    raise AssertionError(
        f"Insight '{insight_type}' was not generated."
    )


# =========================================================
# 1. ORIGINAL BUSINESS INSIGHT TESTS
# =========================================================

def test_five_business_insights_are_generated():

    df = load_clean_data()

    insights = analyze_sales_insights(df)

    assert isinstance(insights, list)
    assert len(insights) == 5

    insight_types = {
        insight["type"]
        for insight in insights
    }

    expected_types = {
        "top_product",
        "top_category",
        "top_region",
        "return_rate",
        "discount_rate",
    }

    assert insight_types == expected_types


def test_top_product_matches_expected_result():

    df = load_clean_data()

    insights = analyze_sales_insights(df)

    top_product = get_insight(
        insights,
        "top_product",
    )

    assert "Smartphone" in top_product["message"]
    assert top_product["value"] == pytest.approx(
        28836881.47,
        abs=0.01,
    )


def test_top_category_matches_expected_result():

    df = load_clean_data()

    insights = analyze_sales_insights(df)

    top_category = get_insight(
        insights,
        "top_category",
    )

    assert "Electronics" in top_category["message"]
    assert top_category["value"] == pytest.approx(
        39995118.83,
        abs=0.01,
    )


def test_top_region_matches_expected_result():

    df = load_clean_data()

    insights = analyze_sales_insights(df)

    top_region = get_insight(
        insights,
        "top_region",
    )

    assert "Karachi" in top_region["message"]
    assert top_region["value"] == pytest.approx(
        22027823.33,
        abs=0.01,
    )


def test_return_and_discount_rates():

    df = load_clean_data()

    insights = analyze_sales_insights(df)

    return_rate = get_insight(
        insights,
        "return_rate",
    )

    discount_rate = get_insight(
        insights,
        "discount_rate",
    )

    assert return_rate["value"] == pytest.approx(
        3.81,
        abs=0.01,
    )

    assert discount_rate["value"] == pytest.approx(
        6.55,
        abs=0.01,
    )


def test_empty_dataset_is_rejected():

    df = pd.DataFrame()

    with pytest.raises(
        ValueError,
        match="Dataset is empty",
    ):
        analyze_sales_insights(df)


def test_missing_column_is_rejected():

    df = load_clean_data()

    df = df.drop(columns=["Product_Name"])

    with pytest.raises(ValueError):
        analyze_sales_insights(df)


def test_insights_do_not_modify_original_dataframe():

    df = load_clean_data()

    original_df = df.copy(deep=True)

    analyze_sales_insights(df)

    pd.testing.assert_frame_equal(
        df,
        original_df,
    )


# =========================================================
# 2. RETURN AND PRODUCT REVENUE TESTS
# =========================================================

def test_returns_are_subtracted_from_product_revenue():

    df = make_test_dataframe()

    insights = analyze_sales_insights(df)

    top_product = get_insight(
        insights,
        "top_product",
    )

    # Product A: 190 - 100 = 90
    # Product B: 150
    # Therefore Product B should rank first.

    assert "Product B" in top_product["message"]

    assert top_product["value"] == pytest.approx(
        150.0,
        abs=0.01,
    )


def test_missing_product_name_is_handled():

    df = make_test_dataframe()

    df.loc[0, "Product_Name"] = None

    insights = analyze_sales_insights(df)

    top_product = get_insight(
        insights,
        "top_product",
    )

    assert "Unspecified" in top_product["message"]


def test_dataset_without_sales_is_rejected():

    df = make_test_dataframe()

    df["Transaction_Type"] = "Return"

    with pytest.raises(ValueError):
        analyze_sales_insights(df)


# =========================================================
# 3. INVALID NUMERIC VALUE TESTS
# =========================================================

@pytest.mark.parametrize(
    "column,value,error_message",
    [
        (
            "Quantity",
            "invalid",
            "Quantity contains missing or invalid numeric values",
        ),
        (
            "Unit_Price",
            float("inf"),
            "Unit_Price contains non-finite numeric values",
        ),
        (
            "Discount_Amount",
            -10.0,
            "Discount_Amount is outside the allowed range",
        ),
        (
            "Quantity",
            -1.0,
            "Quantity must be positive",
        ),
    ],
)
def test_invalid_numeric_values_are_rejected(
    column,
    value,
    error_message,
):

    df = make_test_dataframe()

    # IMPORTANT:
    # Pandas integer/float columns cannot always accept text.
    # Convert the target column to object dtype first.
    # This allows us to test invalid input properly.

    df[column] = df[column].astype(object)

    df.loc[0, column] = value

    with pytest.raises(
        ValueError,
        match=error_message,
    ):
        analyze_sales_insights(df)


# =========================================================
# 4. DISCOUNT VALIDATION
# =========================================================

def test_discount_cannot_exceed_line_gross():

    df = make_test_dataframe()

    # First row gross = 2 * 100 = 200.
    # Discount of 250 is invalid.

    df.loc[0, "Discount_Amount"] = 250.0

    with pytest.raises(ValueError):
        analyze_sales_insights(df)


# =========================================================
# 5. TRANSACTION TYPE VALIDATION
# =========================================================

def test_missing_transaction_type_is_rejected():

    df = make_test_dataframe()

    df.loc[0, "Transaction_Type"] = None

    with pytest.raises(ValueError):
        analyze_sales_insights(df)


# =========================================================
# 6. DUPLICATE COLUMN VALIDATION
# =========================================================

def test_duplicate_column_names_are_rejected():

    df = make_test_dataframe()

    # Create a duplicate Product_Name column.

    df.columns = [
        "Transaction_Type",
        "Product_Name",
        "Product_Name",
        "Region",
        "Quantity",
        "Unit_Price",
        "Discount_Amount",
    ]

    with pytest.raises(
        ValueError,
        match="(?i)duplicate",
    ):
        analyze_sales_insights(df)
