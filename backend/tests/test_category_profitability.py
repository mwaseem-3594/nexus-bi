
import pandas as pd
import pytest

from backend.app.services.metrics.calculator import (
    calculate_category_profitability,
)


def make_category_dataframe():
    return pd.DataFrame([
        {
            "Line_ID": "L001",
            "Original_Line_ID": None,
            "Order_ID": "O001",
            "Transaction_Type": "Sale",
            "Category": "Electronics",
            "Quantity": 2,
            "Unit_Price": 100,
            "Cost_Price": 60,
            "Discount_Amount": 10,
            "Restocked": None,
        },
        {
            "Line_ID": "L002",
            "Original_Line_ID": "L001",
            "Order_ID": "O001",
            "Transaction_Type": "Return",
            "Category": "Electronics",
            "Quantity": 1,
            "Unit_Price": 100,
            "Cost_Price": 999,
            "Discount_Amount": 0,
            "Restocked": True,
        },
    ])


def test_category_revenue_cogs_profit_and_margin():
    dataframe = make_category_dataframe()

    results = calculate_category_profitability(dataframe)

    assert len(results) == 1

    category = results[0]

    assert category["category"] == "Electronics"

    assert category["sales_revenue"] == 190.00
    assert category["net_returns"] == 100.00
    assert category["net_revenue"] == 90.00

    assert category["sales_cogs"] == 120.00
    assert category["restocked_return_cost"] == 60.00
    assert category["net_cogs"] == 60.00

    assert category["gross_profit"] == 30.00
    assert category["gross_profit_margin_percentage"] == 33.3333


def test_multiple_categories_are_calculated_separately():
    dataframe = pd.DataFrame([
        {
            "Line_ID": "L001",
            "Original_Line_ID": None,
            "Order_ID": "O001",
            "Transaction_Type": "Sale",
            "Category": "Electronics",
            "Quantity": 1,
            "Unit_Price": 100,
            "Cost_Price": 60,
            "Discount_Amount": 0,
            "Restocked": None,
        },
        {
            "Line_ID": "L002",
            "Original_Line_ID": None,
            "Order_ID": "O002",
            "Transaction_Type": "Sale",
            "Category": "Furniture",
            "Quantity": 2,
            "Unit_Price": 200,
            "Cost_Price": 120,
            "Discount_Amount": 0,
            "Restocked": None,
        },
    ])

    results = calculate_category_profitability(dataframe)

    assert len(results) == 2

    categories = {
        item["category"]: item
        for item in results
    }

    assert categories["Electronics"]["net_revenue"] == 100.00
    assert categories["Electronics"]["gross_profit"] == 40.00

    assert categories["Furniture"]["net_revenue"] == 400.00
    assert categories["Furniture"]["gross_profit"] == 160.00


def test_return_uses_original_sale_category():
    dataframe = make_category_dataframe()

    # The return appears before its original sale.
    dataframe = dataframe.iloc[::-1].reset_index(drop=True)

    results = calculate_category_profitability(dataframe)

    assert len(results) == 1
    assert results[0]["category"] == "Electronics"
    assert results[0]["net_returns"] == 100.00
    assert results[0]["restocked_return_cost"] == 60.00


def test_return_category_must_match_original_sale():
    dataframe = make_category_dataframe()

    dataframe.loc[1, "Category"] = "Furniture"

    with pytest.raises(ValueError, match="Category"):
        calculate_category_profitability(dataframe)


def test_non_restocked_return_does_not_reverse_cogs():
    dataframe = make_category_dataframe()

    dataframe.loc[1, "Restocked"] = False

    category = calculate_category_profitability(dataframe)[0]

    assert category["restocked_return_cost"] == 0.00
    assert category["net_cogs"] == 120.00
    assert category["gross_profit"] == -30.00


@pytest.mark.parametrize(
    "return_price, expected_net_revenue",
    [
        (100, 0.00),
        (150, -50.00),
    ],
)
def test_margin_is_none_for_non_positive_net_revenue(
    return_price,
    expected_net_revenue,
):
    dataframe = pd.DataFrame([
        {
            "Line_ID": "L001",
            "Original_Line_ID": None,
            "Order_ID": "O001",
            "Transaction_Type": "Sale",
            "Category": "Electronics",
            "Quantity": 1,
            "Unit_Price": 100,
            "Cost_Price": 50,
            "Discount_Amount": 0,
            "Restocked": None,
        },
        {
            "Line_ID": "L002",
            "Original_Line_ID": "L001",
            "Order_ID": "O001",
            "Transaction_Type": "Return",
            "Category": "Electronics",
            "Quantity": 1,
            "Unit_Price": return_price,
            "Cost_Price": 50,
            "Discount_Amount": 0,
            "Restocked": False,
        },
    ])

    category = calculate_category_profitability(dataframe)[0]

    assert category["net_revenue"] == expected_net_revenue
    assert category["gross_profit_margin_percentage"] is None


def test_input_dataframe_is_not_modified():
    dataframe = make_category_dataframe()
    original = dataframe.copy(deep=True)

    calculate_category_profitability(dataframe)

    pd.testing.assert_frame_equal(dataframe, original)


def test_missing_category_column_is_rejected():
    dataframe = make_category_dataframe()
    dataframe = dataframe.drop(columns=["Category"])

    with pytest.raises(ValueError, match="Category"):
        calculate_category_profitability(dataframe)


def test_empty_dataframe_is_rejected():
    dataframe = make_category_dataframe().iloc[0:0]

    with pytest.raises(ValueError, match="empty"):
        calculate_category_profitability(dataframe)

def test_rejects_unrepresentable_category_quantity():
    dataframe = make_category_dataframe()
    dataframe["Quantity"] = ["1e309", "1e309"]

    with pytest.raises(ValueError, match="Calculated quantity exceeds"):
        calculate_category_profitability(dataframe)
