
import pandas as pd
import pytest

from backend.app.services.metrics.calculator import (
    calculate_sales_metrics,
)


def make_retail_dataframe():
    """Create a realistic sale and return scenario."""

    return pd.DataFrame({
        "Line_ID": ["L001", "L002"],
        "Original_Line_ID": [None, "L001"],
        "Order_ID": ["O001", None],
        "Transaction_Type": ["Sale", "Return"],
        "Quantity": [2, 1],
        "Unit_Price": [100, 100],
        "Cost_Price": [60, 999],
        "Discount_Amount": [10, 0],
        "Restocked": [None, True],
    })


def test_sale_and_restocked_return_calculations():

    dataframe = make_retail_dataframe()

    metrics = calculate_sales_metrics(dataframe)

    assert metrics["transaction_line_count"] == 2
    assert metrics["sales_line_count"] == 1
    assert metrics["return_line_count"] == 1
    assert metrics["total_orders"] == 1

    assert metrics["sales_gross"] == 200.00
    assert metrics["sales_discount"] == 10.00
    assert metrics["sales_revenue"] == 190.00

    assert metrics["gross_returns"] == 100.00
    assert metrics["net_returns"] == 100.00
    assert metrics["net_revenue"] == 90.00

    assert metrics["sales_cogs"] == 120.00
    assert metrics["restocked_return_cost"] == 60.00
    assert metrics["net_cogs"] == 60.00

    assert metrics["gross_profit"] == 30.00

    assert metrics["quantity_sold"] == 2.0
    assert metrics["quantity_returned"] == 1.0
    assert metrics["net_quantity_sold"] == 1.0

    assert metrics["return_rate_percentage"] == 50.0
    assert metrics["discount_rate_percentage"] == 5.0
    assert metrics["profit_margin_percentage"] == 33.3333

    assert metrics["average_order_value"] == 90.00


def test_calculator_does_not_modify_input_dataframe():

    dataframe = make_retail_dataframe()

    original_dataframe = dataframe.copy(deep=True)

    calculate_sales_metrics(dataframe)

    pd.testing.assert_frame_equal(
        dataframe,
        original_dataframe,
    )


def test_non_restocked_return_does_not_reverse_inventory_cost():

    dataframe = make_retail_dataframe()

    # Product was returned but cannot be restocked.
    dataframe.loc[1, "Restocked"] = False

    metrics = calculate_sales_metrics(dataframe)

    assert metrics["sales_revenue"] == 190.00
    assert metrics["net_revenue"] == 90.00

    assert metrics["sales_cogs"] == 120.00
    assert metrics["restocked_return_cost"] == 0.00
    assert metrics["net_cogs"] == 120.00

    assert metrics["gross_profit"] == -30.00


def test_multiple_orders_and_returns():

    dataframe = pd.DataFrame({
        "Line_ID": [
            "L001", "L002", "L005", "L003", "L004"
        ],
        "Original_Line_ID": [
            None, None, "L003", None, "L001"
        ],
        "Order_ID": [
            "O001", "O001", None, "O002", None
        ],
        "Transaction_Type": [
            "Sale", "Sale", "Return", "Sale", "Return"
        ],
        "Quantity": [2, 1, 1, 3, 1],
        "Unit_Price": [100, 200, 50, 50, 100],
        "Cost_Price": [60, 120, 999, 30, 999],
        "Discount_Amount": [10, 0, 0, 15, 0],
        "Restocked": [None, None, False, None, True],
    })

    metrics = calculate_sales_metrics(dataframe)

    # Transaction counts
    assert metrics["transaction_line_count"] == 5
    assert metrics["sales_line_count"] == 3
    assert metrics["return_line_count"] == 2

    # Order count
    assert metrics["total_orders"] == 2

    # Revenue calculations
    assert metrics["sales_gross"] == 550.00
    assert metrics["sales_discount"] == 25.00
    assert metrics["sales_revenue"] == 525.00

    assert metrics["gross_returns"] == 150.00
    assert metrics["net_returns"] == 150.00
    assert metrics["net_revenue"] == 375.00

    # Cost calculations
    assert metrics["sales_cogs"] == 330.00
    assert metrics["restocked_return_cost"] == 60.00
    assert metrics["net_cogs"] == 270.00

    # Profit calculations
    assert metrics["gross_profit"] == 105.00
    assert metrics["profit_margin_percentage"] == 28.00

    # Quantity calculations
    assert metrics["quantity_sold"] == 6.0
    assert metrics["quantity_returned"] == 2.0
    assert metrics["net_quantity_sold"] == 4.0

    # Percentage calculations
    assert metrics["return_rate_percentage"] == 33.3333
    assert metrics["discount_rate_percentage"] == 4.5455

    # Average order value
    assert metrics["average_order_value"] == 187.50


def test_detect_excessive_return_quantity():

    dataframe = make_retail_dataframe()

    # Original sale quantity is 2.
    # Customer attempts to return 3.
    dataframe.loc[1, "Quantity"] = 3

    with pytest.raises(
        ValueError,
        match="Returned quantity exceeds original sale quantity",
    ):
        calculate_sales_metrics(dataframe)

def test_multiple_partial_returns_are_calculated_correctly():

    dataframe = make_retail_dataframe()

    # Change the first return from 1 item to 0.5 items.
    dataframe["Quantity"] = dataframe["Quantity"].astype(float)
    dataframe.loc[1, "Quantity"] = 0.5

    # Add another partial return of 0.5 items.
    second_return = dataframe.iloc[[1]].copy()
    second_return.loc[:, "Line_ID"] = "L003"
    second_return.loc[:, "Quantity"] = 0.5

    dataframe = pd.concat(
        [dataframe, second_return],
        ignore_index=True,
    )

    metrics = calculate_sales_metrics(dataframe)

    # Both partial returns should total 1 item.
    assert metrics["quantity_sold"] == 2.0
    assert metrics["quantity_returned"] == 1.0
    assert metrics["net_quantity_sold"] == 1.0

    # Both returns are restocked.
    assert metrics["restocked_return_cost"] == 60.00

    assert metrics["gross_returns"] == 100.00
    assert metrics["net_revenue"] == 90.00
    assert metrics["net_cogs"] == 60.00
    assert metrics["gross_profit"] == 30.00

def test_return_before_original_sale_is_calculated_correctly():

    dataframe = make_retail_dataframe()

    # Put the return before the original sale.
    dataframe = dataframe.iloc[[1, 0]].reset_index(drop=True)

    metrics = calculate_sales_metrics(dataframe)

    assert metrics["quantity_sold"] == 2.0
    assert metrics["quantity_returned"] == 1.0
    assert metrics["net_quantity_sold"] == 1.0

    assert metrics["gross_returns"] == 100.00
    assert metrics["net_revenue"] == 90.00
    assert metrics["net_cogs"] == 60.00
    assert metrics["gross_profit"] == 30.00