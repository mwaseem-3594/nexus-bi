
from decimal import Decimal

import pandas as pd
import pytest

from backend.app.services.metrics.calculator import (
    calculate_product_profitability,
)


def make_product_dataframe():
    return pd.DataFrame([
        {
            "Line_ID": "L001",
            "Original_Line_ID": None,
            "Order_ID": "O001",
            "Transaction_Type": "Sale",
            "Product_ID": "P001",
            "Product_Name": "Smartphone",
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
            "Product_ID": "P001",
            "Product_Name": "Smartphone",
            "Quantity": 1,
            "Unit_Price": 100,
            "Cost_Price": 999,
            "Discount_Amount": 0,
            "Restocked": True,
        },
    ])


def test_product_revenue_cogs_profit_and_margin():
    dataframe = make_product_dataframe()

    results = calculate_product_profitability(dataframe)

    assert len(results) == 1

    product = results[0]

    assert product["product_id"] == "P001"
    assert product["product_name"] == "Smartphone"

    assert product["sales_revenue"] == 190.00
    assert product["net_returns"] == 100.00
    assert product["net_revenue"] == 90.00

    assert product["sales_cogs"] == 120.00
    assert product["restocked_return_cost"] == 60.00
    assert product["net_cogs"] == 60.00

    assert product["gross_profit"] == 30.00
    assert product["gross_profit_margin_percentage"] == 33.3333


def test_products_with_same_name_remain_separate():
    dataframe = pd.DataFrame([
        {
            "Line_ID": "L001",
            "Original_Line_ID": None,
            "Order_ID": "O001",
            "Transaction_Type": "Sale",
            "Product_ID": "P001",
            "Product_Name": "Smartphone",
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
            "Product_ID": "P002",
            "Product_Name": "Smartphone",
            "Quantity": 1,
            "Unit_Price": 200,
            "Cost_Price": 120,
            "Discount_Amount": 0,
            "Restocked": None,
        },
    ])

    results = calculate_product_profitability(dataframe)

    assert len(results) == 2

    products = {
        product["product_id"]: product
        for product in results
    }

    assert products["P001"]["net_revenue"] == 100.00
    assert products["P001"]["gross_profit"] == 40.00

    assert products["P002"]["net_revenue"] == 200.00
    assert products["P002"]["gross_profit"] == 80.00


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
            "Product_ID": "P001",
            "Product_Name": "Laptop",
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
            "Product_ID": "P001",
            "Product_Name": "Laptop",
            "Quantity": 1,
            "Unit_Price": return_price,
            "Cost_Price": 50,
            "Discount_Amount": 0,
            "Restocked": False,
        },
    ])

    product = calculate_product_profitability(dataframe)[0]

    assert product["net_revenue"] == expected_net_revenue
    assert product["gross_profit_margin_percentage"] is None


def test_non_restocked_return_does_not_reverse_cogs():
    dataframe = make_product_dataframe()

    dataframe.loc[1, "Restocked"] = False

    product = calculate_product_profitability(dataframe)[0]

    assert product["restocked_return_cost"] == 0.00
    assert product["net_cogs"] == 120.00
    assert product["gross_profit"] == -30.00


def test_return_uses_original_sale_cost_price():
    dataframe = make_product_dataframe()

    product = calculate_product_profitability(dataframe)[0]

    # The return row has Cost_Price = 999.
    # The original sale has Cost_Price = 60.
    assert product["restocked_return_cost"] == 60.00


def test_return_product_id_must_match_original_sale():
    dataframe = make_product_dataframe()

    dataframe.loc[1, "Product_ID"] = "P999"

    with pytest.raises(ValueError, match="Product_ID"):
        calculate_product_profitability(dataframe)


def test_input_dataframe_is_not_modified():
    dataframe = make_product_dataframe()
    original = dataframe.copy(deep=True)

    calculate_product_profitability(dataframe)

    pd.testing.assert_frame_equal(dataframe, original)


def test_missing_product_id_column_is_rejected():
    dataframe = make_product_dataframe()
    dataframe = dataframe.drop(columns=["Product_ID"])

    with pytest.raises(ValueError, match="Product_ID"):
        calculate_product_profitability(dataframe)


def test_empty_dataframe_is_rejected():
    dataframe = make_product_dataframe().iloc[0:0]

    with pytest.raises(ValueError, match="empty"):
        calculate_product_profitability(dataframe)

def test_products_are_sorted_by_gross_profit_descending():
    dataframe = pd.DataFrame([
        {
            "Line_ID": "L001",
            "Original_Line_ID": None,
            "Order_ID": "O001",
            "Transaction_Type": "Sale",
            "Product_ID": "P001",
            "Product_Name": "Low Profit",
            "Quantity": 1,
            "Unit_Price": 100,
            "Cost_Price": 90,
            "Discount_Amount": 0,
            "Restocked": None,
        },
        {
            "Line_ID": "L002",
            "Original_Line_ID": None,
            "Order_ID": "O002",
            "Transaction_Type": "Sale",
            "Product_ID": "P002",
            "Product_Name": "Highest Profit",
            "Quantity": 1,
            "Unit_Price": 300,
            "Cost_Price": 100,
            "Discount_Amount": 0,
            "Restocked": None,
        },
        {
            "Line_ID": "L003",
            "Original_Line_ID": None,
            "Order_ID": "O003",
            "Transaction_Type": "Sale",
            "Product_ID": "P003",
            "Product_Name": "Medium Profit",
            "Quantity": 1,
            "Unit_Price": 200,
            "Cost_Price": 150,
            "Discount_Amount": 0,
            "Restocked": None,
        },
    ])

    results = calculate_product_profitability(dataframe)

    assert [item["product_id"] for item in results] == [
        "P002",
        "P003",
        "P001",
    ]

    assert [item["gross_profit"] for item in results] == [
        200.00,
        50.00,
        10.00,
    ]

def test_rejects_unrepresentable_product_quantity():
    dataframe = make_product_dataframe()
    dataframe["Quantity"] = ["1e309", "1e309"]

    with pytest.raises(ValueError, match="Calculated quantity exceeds"):
        calculate_product_profitability(dataframe)
