"""Financial metrics for validated Nexus BI retail transaction data."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import pandas as pd


METRIC_REQUIRED_COLUMNS = {
    "Order_ID",
    "Transaction_Type",
    "Quantity",
    "Unit_Price",
    "Cost_Price",
    "Discount_Amount",
    "Restocked",
}

CENT = Decimal("0.01")
FOUR_DECIMALS = Decimal("0.0001")
ZERO = Decimal("0")


def _to_decimal(value, column: str, row_number: int) -> Decimal:
    """Convert a cell to Decimal without introducing binary-float arithmetic."""
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(
            f"{column} contains an invalid number at spreadsheet row {row_number}."
        ) from None

    if not number.is_finite():
        raise ValueError(
            f"{column} contains a non-finite number at spreadsheet row {row_number}."
        )
    return number


def _money(value: Decimal) -> float:
    """Round a monetary result to two decimal places (nearest paisa)."""
    return float(value.quantize(CENT, rounding=ROUND_HALF_UP))


def calculate_sales_metrics(dataframe: pd.DataFrame) -> dict:
    """
    Calculate core retail financial metrics from a validated transaction DataFrame.

    Assumptions:
    - Each row is one transaction line.
    - Transaction_Type is either "Sale" or "Return".
    - Quantity is positive for both sales and returns.
    - Discount_Amount is the total discount for the transaction line.
    - Returned-item COGS is reversed only when Restocked is True.
    - Tax and shipping are excluded.

    Monetary calculations use Decimal to avoid binary floating-point
    arithmetic in financial totals.
    """
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")

    missing_columns = sorted(METRIC_REQUIRED_COLUMNS - set(dataframe.columns))
    if missing_columns:
        raise ValueError(f"Missing required metric columns: {missing_columns}")

    if dataframe.empty:
        raise ValueError("Cannot calculate sales metrics from an empty dataset.")

    if dataframe["Transaction_Type"].isna().any():
        raise ValueError("Transaction_Type contains missing values.")

    invalid_types = set(dataframe["Transaction_Type"].unique()) - {"Sale", "Return"}
    if invalid_types:
        raise ValueError(
            "Transaction_Type must contain only 'Sale' and 'Return'. "
            "Validate the dataset before calculating metrics."
        )

    sales_gross = ZERO
    sales_discount = ZERO
    sales_cogs = ZERO
    gross_returns = ZERO
    return_discount = ZERO
    restocked_return_cost = ZERO

    total_orders = int(
        dataframe.loc[
            dataframe["Transaction_Type"].eq("Sale"), "Order_ID"
        ].dropna().nunique()
    )

    for position, row in enumerate(dataframe.itertuples(index=False), start=2):
        values = row._asdict()

        transaction_type = values["Transaction_Type"]
        quantity = _to_decimal(values["Quantity"], "Quantity", position)
        unit_price = _to_decimal(values["Unit_Price"], "Unit_Price", position)
        cost_price = _to_decimal(values["Cost_Price"], "Cost_Price", position)
        discount = _to_decimal(
            values["Discount_Amount"], "Discount_Amount", position
        )

        if quantity <= ZERO:
            raise ValueError(f"Quantity must be positive at spreadsheet row {position}.")
        if unit_price < ZERO or cost_price < ZERO:
            raise ValueError(
                f"Unit_Price and Cost_Price cannot be negative at spreadsheet row {position}."
            )

        line_gross = quantity * unit_price
        line_cost = quantity * cost_price

        if discount < ZERO or discount > line_gross:
            raise ValueError(
                f"Discount_Amount is outside the allowed range at spreadsheet row {position}."
            )

        if transaction_type == "Sale":
            sales_gross += line_gross
            sales_discount += discount
            sales_cogs += line_cost
        else:
            restocked = values["Restocked"]
            if not isinstance(restocked, bool):
                # numpy.bool_ and Python bool both commonly occur in pandas data.
                try:
                    import numpy as np
                    is_bool = isinstance(restocked, np.bool_)
                except ImportError:
                    is_bool = False
                if not is_bool:
                    raise ValueError(
                        "Return records must have a Boolean Restocked value "
                        f"at spreadsheet row {position}."
                    )

            gross_returns += line_gross
            return_discount += discount
            if bool(restocked):
                restocked_return_cost += line_cost

    sales_revenue = sales_gross - sales_discount
    net_returns = gross_returns - return_discount
    net_revenue = sales_revenue - net_returns
    net_cogs = sales_cogs - restocked_return_cost
    gross_profit = net_revenue - net_cogs

    average_order_value = (
        net_revenue / Decimal(total_orders) if total_orders else None
    )
    profit_margin = (
        gross_profit / net_revenue * Decimal("100")
        if net_revenue != ZERO
        else None
    )

    return {
        "currency": "PKR",
        "transaction_line_count": int(len(dataframe)),
        "sales_line_count": int(dataframe["Transaction_Type"].eq("Sale").sum()),
        "return_line_count": int(dataframe["Transaction_Type"].eq("Return").sum()),
        "total_orders": total_orders,
        "sales_gross": _money(sales_gross),
        "sales_discount": _money(sales_discount),
        "sales_revenue": _money(sales_revenue),
        "gross_returns": _money(gross_returns),
        "return_discount": _money(return_discount),
        "net_returns": _money(net_returns),
        "net_revenue": _money(net_revenue),
        "sales_cogs": _money(sales_cogs),
        "restocked_return_cost": _money(restocked_return_cost),
        "net_cogs": _money(net_cogs),
        "gross_profit": _money(gross_profit),
        "profit_margin_percentage": (
            float(profit_margin.quantize(FOUR_DECIMALS, rounding=ROUND_HALF_UP))
            if profit_margin is not None
            else None
        ),
        "average_order_value": (
            _money(average_order_value)
            if average_order_value is not None
            else None
        ),
    }
