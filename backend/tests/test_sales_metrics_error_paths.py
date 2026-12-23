
import numpy as np
import pandas as pd
import pytest

from backend.app.services.metrics.calculator import calculate_sales_metrics


def make_sales_dataframe():
    """Create a valid sales transaction for testing."""

    return pd.DataFrame({
        "Line_ID": ["L001"],
        "Original_Line_ID": [None],
        "Order_ID": ["O001"],
        "Transaction_Type": ["Sale"],
        "Quantity": [2],
        "Unit_Price": [100],
        "Cost_Price": [60],
        "Discount_Amount": [10],
        "Restocked": [None],
    })


def make_return_dataframe():
    """Create a valid sale and its return."""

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


# 1. Invalid input type
def test_rejects_non_dataframe():
    with pytest.raises(TypeError, match="Pandas DataFrame"):
        calculate_sales_metrics(None)


# 2. Duplicate column names
def test_rejects_duplicate_columns():
    dataframe = make_sales_dataframe()
    dataframe.columns = [
        "Line_ID",
        "Line_ID",
        "Order_ID",
        "Transaction_Type",
        "Quantity",
        "Unit_Price",
        "Cost_Price",
        "Discount_Amount",
        "Restocked",
    ]

    with pytest.raises(ValueError, match="duplicate column"):
        calculate_sales_metrics(dataframe)


# 3. Missing required columns
def test_rejects_missing_required_columns():
    dataframe = make_sales_dataframe()
    dataframe = dataframe.drop(columns=["Order_ID"])

    with pytest.raises(ValueError, match="Missing required metric columns"):
        calculate_sales_metrics(dataframe)


# 4. Empty dataframe
def test_rejects_empty_dataframe():
    dataframe = make_sales_dataframe().iloc[0:0]

    with pytest.raises(ValueError, match="empty dataset"):
        calculate_sales_metrics(dataframe)


# 5. Missing transaction type
def test_rejects_missing_transaction_type():
    dataframe = make_sales_dataframe()
    dataframe.loc[0, "Transaction_Type"] = None

    with pytest.raises(ValueError, match="Transaction_Type"):
        calculate_sales_metrics(dataframe)


# 6. Invalid transaction type
def test_rejects_invalid_transaction_type():
    dataframe = make_sales_dataframe()
    dataframe.loc[0, "Transaction_Type"] = "Invalid"

    with pytest.raises(ValueError, match="only 'Sale' and 'Return'"):
        calculate_sales_metrics(dataframe)


# 7. Missing Line_ID
def test_rejects_missing_line_id():
    dataframe = make_sales_dataframe()
    dataframe.loc[0, "Line_ID"] = None

    with pytest.raises(ValueError, match="Line_ID"):
        calculate_sales_metrics(dataframe)


# 8. Duplicate Line_ID
def test_rejects_duplicate_line_ids():
    dataframe = make_return_dataframe()
    dataframe.loc[1, "Line_ID"] = "L001"

    with pytest.raises(ValueError, match="Line_ID must be unique"):
        calculate_sales_metrics(dataframe)


# 9. Missing Order_ID
def test_sale_requires_order_id():
    dataframe = make_sales_dataframe()
    dataframe.loc[0, "Order_ID"] = None

    with pytest.raises(ValueError, match="valid Order_ID"):
        calculate_sales_metrics(dataframe)


# 10. Sale must not reference another sale
def test_sale_cannot_have_original_line_id():
    dataframe = make_sales_dataframe()
    dataframe.loc[0, "Original_Line_ID"] = "L999"

    with pytest.raises(ValueError, match="must not have an Original_Line_ID"):
        calculate_sales_metrics(dataframe)


# 11. Invalid original sale cost
def test_rejects_invalid_sale_cost_price():
    dataframe = make_sales_dataframe()
    dataframe["Cost_Price"] = ["invalid"]

    with pytest.raises(ValueError, match="Cost_Price contains an invalid number"):
        calculate_sales_metrics(dataframe)


# 12. Negative original sale cost
def test_rejects_negative_sale_cost_price():
    dataframe = make_sales_dataframe()
    dataframe["Cost_Price"] = [-10]

    with pytest.raises(ValueError, match="Cost_Price cannot be negative"):
        calculate_sales_metrics(dataframe)


# 13. Invalid quantity
def test_rejects_invalid_quantity():
    dataframe = make_sales_dataframe()
    dataframe["Quantity"] = ["invalid"]

    with pytest.raises(ValueError, match="Quantity contains an invalid number"):
        calculate_sales_metrics(dataframe)


# 14. Non-finite quantity
def test_rejects_infinite_quantity():
    dataframe = make_sales_dataframe()
    dataframe["Quantity"] = [np.inf]

    with pytest.raises(ValueError, match="Quantity contains a non-finite number"):
        calculate_sales_metrics(dataframe)


# 15. Zero quantity
def test_rejects_zero_quantity():
    dataframe = make_sales_dataframe()
    dataframe["Quantity"] = [0]

    with pytest.raises(ValueError, match="Quantity must be positive"):
        calculate_sales_metrics(dataframe)


# 16. Negative unit price
def test_rejects_negative_unit_price():
    dataframe = make_sales_dataframe()
    dataframe["Unit_Price"] = [-10]

    with pytest.raises(ValueError, match="cannot be negative"):
        calculate_sales_metrics(dataframe)


# 17. Negative discount
def test_rejects_negative_discount():
    dataframe = make_sales_dataframe()
    dataframe["Discount_Amount"] = [-5]

    with pytest.raises(ValueError, match="Discount_Amount is outside"):
        calculate_sales_metrics(dataframe)


# 18. Discount greater than line gross
def test_rejects_excessive_discount():
    dataframe = make_sales_dataframe()
    dataframe["Discount_Amount"] = [500]

    with pytest.raises(ValueError, match="Discount_Amount is outside"):
        calculate_sales_metrics(dataframe)


# 19. Return must have Boolean Restocked
def test_return_requires_boolean_restocked():
    dataframe = make_return_dataframe()
    dataframe.loc[1, "Restocked"] = "Yes"

    with pytest.raises(ValueError, match="Boolean Restocked"):
        calculate_sales_metrics(dataframe)


# 20. Return must reference an original sale
def test_return_requires_original_line_id():
    dataframe = make_return_dataframe()
    dataframe.loc[1, "Original_Line_ID"] = None

    with pytest.raises(ValueError, match="reference an original sale"):
        calculate_sales_metrics(dataframe)


# 21. Return must reference an existing sale
def test_return_rejects_nonexistent_original_sale():
    dataframe = make_return_dataframe()
    dataframe.loc[1, "Original_Line_ID"] = "L999"

    with pytest.raises(ValueError, match="does not exist"):
        calculate_sales_metrics(dataframe)


def test_rejects_unrepresentable_monetary_result():
    dataframe = make_sales_dataframe()
    dataframe["Unit_Price"] = [1e308]
    dataframe["Cost_Price"] = [1e308]

    with pytest.raises(
        ValueError,
        match="supported numeric range",
    ):
        calculate_sales_metrics(dataframe)

def test_rejects_unrepresentable_quantity_result():
    dataframe = make_sales_dataframe()
    dataframe["Quantity"] = ["1e309"]
    dataframe["Unit_Price"] = [0]
    dataframe["Cost_Price"] = [0]
    dataframe["Discount_Amount"] = [0]

    with pytest.raises(ValueError, match="Calculated quantity exceeds"):
        calculate_sales_metrics(dataframe)


def test_rejects_unrepresentable_percentage_result():
    dataframe = make_sales_dataframe()
    dataframe["Quantity"] = [1]
    dataframe["Unit_Price"] = ["1e-300"]
    dataframe["Cost_Price"] = ["1e25"]
    dataframe["Discount_Amount"] = [0]

    with pytest.raises(ValueError, match="Calculated percentage exceeds"):
        calculate_sales_metrics(dataframe)
