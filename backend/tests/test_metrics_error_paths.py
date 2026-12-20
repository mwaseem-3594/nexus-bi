
import pandas as pd
import pytest

from backend.app.services.metrics.calculator import (
    calculate_product_profitability,
    calculate_category_profitability,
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


CALCULATORS = [
    (calculate_product_profitability, make_product_dataframe),
    (calculate_category_profitability, make_category_dataframe),
]


@pytest.mark.parametrize("calculator,dataframe_factory", CALCULATORS)
def test_non_dataframe_input_is_rejected(calculator, dataframe_factory):
    with pytest.raises(TypeError, match="Pandas DataFrame"):
        calculator(None)


@pytest.mark.parametrize("calculator,dataframe_factory", CALCULATORS)
def test_duplicate_columns_are_rejected(calculator, dataframe_factory):
    dataframe = dataframe_factory()

    dataframe.columns = [
        *dataframe.columns[:-1],
        dataframe.columns[0],
    ]

    with pytest.raises(ValueError, match="duplicate"):
        calculator(dataframe)


@pytest.mark.parametrize("calculator,dataframe_factory", CALCULATORS)
def test_missing_required_metric_column_is_rejected(
    calculator,
    dataframe_factory,
):
    dataframe = dataframe_factory().drop(columns=["Quantity"])

    with pytest.raises(ValueError, match="Missing required"):
        calculator(dataframe)


@pytest.mark.parametrize("calculator,dataframe_factory", CALCULATORS)
def test_missing_transaction_type_is_rejected(
    calculator,
    dataframe_factory,
):
    dataframe = dataframe_factory()
    dataframe.loc[0, "Transaction_Type"] = None

    with pytest.raises(ValueError, match="missing"):
        calculator(dataframe)


@pytest.mark.parametrize("calculator,dataframe_factory", CALCULATORS)
def test_invalid_transaction_type_is_rejected(
    calculator,
    dataframe_factory,
):
    dataframe = dataframe_factory()
    dataframe.loc[0, "Transaction_Type"] = "Refund"

    with pytest.raises(ValueError, match="Transaction_Type"):
        calculator(dataframe)


@pytest.mark.parametrize("calculator,dataframe_factory", CALCULATORS)
def test_missing_line_id_is_rejected(calculator, dataframe_factory):
    dataframe = dataframe_factory()
    dataframe.loc[0, "Line_ID"] = None

    with pytest.raises(ValueError, match="Line_ID"):
        calculator(dataframe)


@pytest.mark.parametrize("calculator,dataframe_factory", CALCULATORS)
def test_duplicate_line_ids_are_rejected(
    calculator,
    dataframe_factory,
):
    dataframe = dataframe_factory()
    dataframe.loc[1, "Line_ID"] = "L001"

    with pytest.raises(ValueError, match="unique"):
        calculator(dataframe)


@pytest.mark.parametrize("calculator,dataframe_factory", CALCULATORS)
def test_sale_cannot_reference_an_original_line(
    calculator,
    dataframe_factory,
):
    dataframe = dataframe_factory()
    dataframe.loc[0, "Original_Line_ID"] = "L999"

    with pytest.raises(ValueError, match="must not have an Original_Line_ID"):
        calculator(dataframe)


@pytest.mark.parametrize("calculator,dataframe_factory", CALCULATORS)
@pytest.mark.parametrize("value", ["invalid", float("inf")])
def test_invalid_sale_cost_is_rejected(
    calculator,
    dataframe_factory,
    value,
):
    dataframe = dataframe_factory()

    dataframe["Cost_Price"] = dataframe["Cost_Price"].astype(object)
    dataframe.loc[0, "Cost_Price"] = value

    with pytest.raises(ValueError, match="Cost_Price"):
        calculator(dataframe)


@pytest.mark.parametrize("calculator,dataframe_factory", CALCULATORS)
def test_negative_sale_cost_is_rejected(
    calculator,
    dataframe_factory,
):
    dataframe = dataframe_factory()
    dataframe.loc[0, "Cost_Price"] = -10

    with pytest.raises(ValueError, match="Cost_Price cannot be negative"):
        calculator(dataframe)


@pytest.mark.parametrize("calculator,dataframe_factory", CALCULATORS)
@pytest.mark.parametrize(
    "column,value,error",
    [
        ("Quantity", "invalid", "invalid number"),
        ("Quantity", float("inf"), "non-finite"),
        ("Quantity", 0, "Quantity must be positive"),
        ("Quantity", -1, "Quantity must be positive"),
        ("Unit_Price", "invalid", "invalid number"),
        ("Unit_Price", -10, "cannot be negative"),
        ("Discount_Amount", -1, "outside the allowed range"),
        ("Discount_Amount", 1000, "outside the allowed range"),
    ],
)
def test_invalid_transaction_values_are_rejected(
    calculator,
    dataframe_factory,
    column,
    value,
    error,
):
    dataframe = dataframe_factory()

    dataframe[column] = dataframe[column].astype(object)
    dataframe.loc[0, column] = value

    with pytest.raises(ValueError, match=error):
        calculator(dataframe)


@pytest.mark.parametrize("calculator,dataframe_factory", CALCULATORS)
def test_return_requires_boolean_restocked_value(
    calculator,
    dataframe_factory,
):
    dataframe = dataframe_factory()
    dataframe.loc[1, "Restocked"] = "yes"

    with pytest.raises(ValueError, match="Boolean Restocked"):
        calculator(dataframe)


@pytest.mark.parametrize("calculator,dataframe_factory", CALCULATORS)
def test_return_requires_original_line_id(
    calculator,
    dataframe_factory,
):
    dataframe = dataframe_factory()
    dataframe.loc[1, "Original_Line_ID"] = None

    with pytest.raises(ValueError, match="reference an original sale"):
        calculator(dataframe)


@pytest.mark.parametrize("calculator,dataframe_factory", CALCULATORS)
def test_return_requires_existing_original_sale(
    calculator,
    dataframe_factory,
):
    dataframe = dataframe_factory()
    dataframe.loc[1, "Original_Line_ID"] = "L999"

    with pytest.raises(ValueError, match="does not exist"):
        calculator(dataframe)


def test_sale_requires_valid_product_id():
    dataframe = make_product_dataframe()
    dataframe.loc[0, "Product_ID"] = None

    with pytest.raises(ValueError, match="valid Product_ID"):
        calculate_product_profitability(dataframe)


@pytest.mark.parametrize("product_name", [None, "", "   "])
def test_sale_requires_valid_product_name(product_name):
    dataframe = make_product_dataframe()
    dataframe.loc[0, "Product_Name"] = product_name

    with pytest.raises(ValueError, match="valid Product_Name"):
        calculate_product_profitability(dataframe)


@pytest.mark.parametrize("category", [None, "", "   "])
def test_sale_requires_valid_category(category):
    dataframe = make_category_dataframe()
    dataframe.loc[0, "Category"] = category

    with pytest.raises(ValueError, match="valid Category"):
        calculate_category_profitability(dataframe)

@pytest.mark.parametrize(
    "calculator,dataframe_factory",
    CALCULATORS,
)
def test_profitability_calculates_correct_financial_results(
    calculator,
    dataframe_factory,
):
    dataframe = dataframe_factory()

    results = calculator(dataframe)

    assert len(results) == 1

    result = results[0]

    # Quantity calculations
    assert result["quantity_sold"] == 2
    assert result["quantity_returned"] == 1

    # Sales calculations
    assert result["sales_gross"] == 200.00
    assert result["sales_discount"] == 10.00
    assert result["sales_revenue"] == 190.00

    # Return calculations
    assert result["gross_returns"] == 100.00
    assert result["net_returns"] == 100.00
    assert result["net_revenue"] == 90.00

    # Cost and profit calculations
    assert result["sales_cogs"] == 120.00
    assert result["restocked_return_cost"] == 60.00
    assert result["net_cogs"] == 60.00
    assert result["gross_profit"] == 30.00


@pytest.mark.parametrize(
    "calculator,dataframe_factory",
    CALCULATORS,
)
def test_profitability_does_not_change_original_dataframe(
    calculator,
    dataframe_factory,
):
    dataframe = dataframe_factory()
    original_dataframe = dataframe.copy(deep=True)

    calculator(dataframe)

    pd.testing.assert_frame_equal(
        dataframe,
        original_dataframe,
    )