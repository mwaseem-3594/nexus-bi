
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


# =========================================================
# 7. EVIDENCE AND RECOMMENDATION TESTS
# =========================================================

def test_all_insights_include_evidence_and_recommendations():

    df = make_test_dataframe()

    insights = analyze_sales_insights(df)

    assert len(insights) == 5

    for insight in insights:
        assert isinstance(insight["evidence"], dict)
        assert insight["evidence"]

        assert isinstance(insight["recommendation"], str)
        assert insight["recommendation"].strip()


def test_top_product_evidence_matches_calculated_revenue():

    df = make_test_dataframe()

    insights = analyze_sales_insights(df)

    top_product = get_insight(
        insights,
        "top_product",
    )

    assert top_product["evidence"]["group_value"] == "Product B"
    assert top_product["evidence"]["net_revenue"] == 150.0
    assert top_product["evidence"]["ranking_basis"] == "net_revenue"
    assert top_product["evidence"]["currency"] == "PKR"


def test_return_rate_evidence_contains_quantities():

    df = make_test_dataframe()

    insights = analyze_sales_insights(df)

    return_rate = get_insight(
        insights,
        "return_rate",
    )

    assert return_rate["evidence"]["total_sold_quantity"] == 3.0
    assert return_rate["evidence"]["total_returned_quantity"] == 1.0

    assert return_rate["evidence"]["return_rate_percentage"] == pytest.approx(
        33.33,
        abs=0.01,
    )


def test_discount_rate_evidence_contains_financial_values():

    df = make_test_dataframe()

    insights = analyze_sales_insights(df)

    discount_rate = get_insight(
        insights,
        "discount_rate",
    )

    # Gross sales = (2 * 100) + (1 * 150) = 350
    # Sales discount = 10
    # Discount rate = 10 / 350 * 100 = 2.857...

    assert discount_rate["evidence"]["gross_sales"] == 350.0
    assert discount_rate["evidence"]["total_sales_discount"] == 10.0

    assert discount_rate["value"] == pytest.approx(
        2.86,
        abs=0.01,
    )


def test_blank_product_names_are_grouped_as_unspecified():

    df = make_test_dataframe()

    # Only the first sale has a blank product name.
    # Its net revenue is 190, which should make
    # "Unspecified" the top product.

    df.loc[0, "Product_Name"] = " "

    insights = analyze_sales_insights(df)

    top_product = get_insight(
        insights,
        "top_product",
    )

    assert top_product["evidence"]["group_value"] == "Unspecified"
    assert top_product["value"] == 190.0


def test_decimal_calculations_avoid_float_accumulation_errors():

    df = pd.DataFrame({
        "Transaction_Type": ["Sale", "Sale"],
        "Product_Name": ["Product A", "Product A"],
        "Category": ["Category A", "Category A"],
        "Region": ["Region A", "Region A"],
        "Quantity": [1, 1],
        "Unit_Price": [0.10, 0.20],
        "Discount_Amount": [0.00, 0.00],
    })

    insights = analyze_sales_insights(df)

    top_product = get_insight(
        insights,
        "top_product",
    )

    assert top_product["value"] == 0.30
    assert top_product["evidence"]["net_revenue"] == 0.30


def test_insights_preserve_original_output_fields():

    df = make_test_dataframe()

    insights = analyze_sales_insights(df)

    required_fields = {
        "type",
        "title",
        "message",
        "value",
        "evidence",
        "recommendation",
    }

    for insight in insights:
        assert required_fields.issubset(insight.keys())

# =========================================================
# 8. ADVANCED PROFITABILITY INSIGHT TESTS
# =========================================================

def make_product_profitability():
    """Create controlled product profitability records."""

    return [
        {
            "product_id": "P001",
            "product_name": "Product A",
            "gross_profit": 100.0,
            "currency": "PKR",
        },
        {
            "product_id": "P002",
            "product_name": "Product B",
            "gross_profit": 300.0,
            "currency": "PKR",
        },
        {
            "product_id": "P003",
            "product_name": "Product C",
            "gross_profit": 200.0,
            "currency": "PKR",
        },
    ]


def make_category_profitability():
    """Create controlled category profitability records."""

    return [
        {
            "category": "Electronics",
            "gross_profit": 800.0,
            "currency": "PKR",
        },
        {
            "category": "Groceries",
            "gross_profit": 250.0,
            "currency": "PKR",
        },
        {
            "category": "Accessories",
            "gross_profit": 500.0,
            "currency": "PKR",
        },
    ]


def generate_profitability_insights(
    product_records=None,
    category_records=None,
):
    """Generate insights using controlled profitability records."""

    if product_records is None:
        product_records = make_product_profitability()

    if category_records is None:
        category_records = make_category_profitability()

    return analyze_sales_insights(
        make_test_dataframe(),
        product_profitability=product_records,
        category_profitability=category_records,
    )


def test_all_eleven_insights_are_generated():

    insights = generate_profitability_insights()

    assert len(insights) == 11

    expected_types = {
        "top_product",
        "top_category",
        "top_region",
        "return_rate",
        "discount_rate",
        "most_profitable_product",
        "least_profitable_product",
        "most_profitable_category",
        "least_profitable_category",
        "loss_making_products",
        "loss_making_categories",
    }

    actual_types = {
        insight["type"]
        for insight in insights
    }

    assert actual_types == expected_types


def test_most_profitable_product_is_selected_by_gross_profit():

    insights = generate_profitability_insights()

    insight = get_insight(
        insights,
        "most_profitable_product",
    )

    assert insight["evidence"]["product_id"] == "P002"
    assert insight["evidence"]["product_name"] == "Product B"
    assert insight["value"] == 300.0
    assert insight["evidence"]["ranking_basis"] == "gross_profit"


def test_least_profitable_product_is_selected_by_gross_profit():

    insights = generate_profitability_insights()

    insight = get_insight(
        insights,
        "least_profitable_product",
    )

    assert insight["evidence"]["product_id"] == "P001"
    assert insight["evidence"]["product_name"] == "Product A"
    assert insight["value"] == 100.0


def test_most_profitable_category_is_selected():

    insights = generate_profitability_insights()

    insight = get_insight(
        insights,
        "most_profitable_category",
    )

    assert insight["evidence"]["category"] == "Electronics"
    assert insight["value"] == 800.0


def test_least_profitable_category_is_selected():

    insights = generate_profitability_insights()

    insight = get_insight(
        insights,
        "least_profitable_category",
    )

    assert insight["evidence"]["category"] == "Groceries"
    assert insight["value"] == 250.0


def test_loss_making_products_are_detected():

    products = [
        {
            "product_id": "P001",
            "product_name": "Product A",
            "gross_profit": 100.0,
            "currency": "PKR",
        },
        {
            "product_id": "P002",
            "product_name": "Product B",
            "gross_profit": -50.0,
            "currency": "PKR",
        },
        {
            "product_id": "P003",
            "product_name": "Product C",
            "gross_profit": -25.0,
            "currency": "PKR",
        },
    ]

    insights = generate_profitability_insights(
        product_records=products,
    )

    insight = get_insight(
        insights,
        "loss_making_products",
    )

    assert insight["value"] == 2
    assert insight["evidence"]["loss_making_count"] == 2

    loss_ids = {
        item["product_id"]
        for item in insight["evidence"]["entities"]
    }

    assert loss_ids == {"P002", "P003"}


def test_loss_making_categories_are_detected():

    categories = [
        {
            "category": "Electronics",
            "gross_profit": 800.0,
            "currency": "PKR",
        },
        {
            "category": "Groceries",
            "gross_profit": -150.0,
            "currency": "PKR",
        },
        {
            "category": "Accessories",
            "gross_profit": -50.0,
            "currency": "PKR",
        },
    ]

    insights = generate_profitability_insights(
        category_records=categories,
    )

    insight = get_insight(
        insights,
        "loss_making_categories",
    )

    assert insight["value"] == 2

    loss_categories = {
        item["category"]
        for item in insight["evidence"]["entities"]
    }

    assert loss_categories == {"Groceries", "Accessories"}


def test_no_loss_making_entities_are_reported():

    insights = generate_profitability_insights()

    products = get_insight(
        insights,
        "loss_making_products",
    )

    categories = get_insight(
        insights,
        "loss_making_categories",
    )

    assert products["value"] == 0
    assert products["evidence"]["entities"] == []
    assert "No products have negative gross profit" in products["message"]

    assert categories["value"] == 0
    assert categories["evidence"]["entities"] == []
    assert "No categories have negative gross profit" in categories["message"]


def test_different_product_ids_with_same_name_remain_separate():

    products = [
        {
            "product_id": "P001",
            "product_name": "Smartphone",
            "gross_profit": 100.0,
            "currency": "PKR",
        },
        {
            "product_id": "P002",
            "product_name": "Smartphone",
            "gross_profit": 500.0,
            "currency": "PKR",
        },
    ]

    insights = generate_profitability_insights(
        product_records=products,
    )

    most_profitable = get_insight(
        insights,
        "most_profitable_product",
    )

    least_profitable = get_insight(
        insights,
        "least_profitable_product",
    )

    assert most_profitable["evidence"]["product_id"] == "P002"
    assert least_profitable["evidence"]["product_id"] == "P001"

    assert most_profitable["value"] == 500.0
    assert least_profitable["value"] == 100.0


def test_exactly_one_loss_making_product_uses_singular_grammar():

    products = [
        {
            "product_id": "P001",
            "product_name": "Product A",
            "gross_profit": -50.0,
            "currency": "PKR",
        },
        {
            "product_id": "P002",
            "product_name": "Product B",
            "gross_profit": 200.0,
            "currency": "PKR",
        },
    ]

    insights = generate_profitability_insights(
        product_records=products,
    )

    insight = get_insight(
        insights,
        "loss_making_products",
    )

    assert insight["value"] == 1
    assert insight["message"] == (
        "1 product has negative gross profit."
    )


@pytest.mark.parametrize(
    "product_records,category_records",
    [
        ([], make_category_profitability()),
        (make_product_profitability(), []),
    ],
)
def test_empty_profitability_records_are_rejected(
    product_records,
    category_records,
):

    with pytest.raises(
        ValueError,
        match="No .* profitability records were provided",
    ):
        generate_profitability_insights(
            product_records=product_records,
            category_records=category_records,
        )


def test_profitability_insights_include_evidence_and_recommendations():

    insights = generate_profitability_insights()

    profitability_types = {
        "most_profitable_product",
        "least_profitable_product",
        "most_profitable_category",
        "least_profitable_category",
        "loss_making_products",
        "loss_making_categories",
    }

    for insight in insights:
        if insight["type"] not in profitability_types:
            continue

        assert isinstance(insight["evidence"], dict)
        assert insight["evidence"]

        assert isinstance(insight["recommendation"], str)
        assert insight["recommendation"].strip()


def test_rejects_unrepresentable_insight_revenue():
    dataframe = make_test_dataframe().astype({"Unit_Price": "object"})
    dataframe.loc[0, "Unit_Price"] = "1e30"

    with pytest.raises(ValueError, match="supported numeric range"):
        analyze_sales_insights(dataframe)


def test_rejects_unrepresentable_insight_quantity():
    dataframe = make_test_dataframe().astype({"Quantity": "object"})
    dataframe.loc[0, "Quantity"] = "1e400"
    dataframe.loc[0, "Unit_Price"] = 0
    dataframe.loc[0, "Discount_Amount"] = 0

    with pytest.raises(ValueError, match="sold quantity"):
        analyze_sales_insights(dataframe)
