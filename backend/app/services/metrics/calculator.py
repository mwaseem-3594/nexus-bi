
"""Financial metrics for validated Nexus BI retail transaction data."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import numpy as np
import pandas as pd


METRIC_REQUIRED_COLUMNS = {
    "Line_ID",
    "Original_Line_ID",
    "Order_ID",
    "Transaction_Type",
    "Quantity",
    "Unit_Price",
    "Cost_Price",
    "Discount_Amount",
    "Restocked",
}

METRIC_COLUMNS = (
    "Line_ID",
    "Original_Line_ID",
    "Transaction_Type",
    "Quantity",
    "Unit_Price",
    "Cost_Price",
    "Discount_Amount",
    "Restocked",
)

CENT = Decimal("0.01")
FOUR_DECIMALS = Decimal("0.0001")
ZERO = Decimal("0")


def _to_decimal(value, column: str, row_number: int) -> Decimal:
    """Convert a value into a finite Decimal safely."""

    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(
            f"{column} contains an invalid number "
            f"at spreadsheet row {row_number}."
        ) from None

    if not number.is_finite():
        raise ValueError(
            f"{column} contains a non-finite number "
            f"at spreadsheet row {row_number}."
        )

    return number


def _money(value: Decimal) -> float:
    """Round a monetary result to two decimal places."""

    return float(
        value.quantize(
            CENT,
            rounding=ROUND_HALF_UP,
        )
    )


def _normalize_identifier(value) -> str | None:
    """Normalize an identifier for matching sale and return lines."""

    if pd.isna(value):
        return None

    normalized = str(value).strip()
    return normalized if normalized else None


def calculate_sales_metrics(dataframe: pd.DataFrame) -> dict:
    """
    Calculate core retail financial metrics.

    Assumptions:
    - Each row represents one transaction line.
    - Transaction_Type is Sale or Return.
    - Quantity is positive for sales and returns.
    - Discount_Amount is the total discount per line.
    - Returns reference an existing original sale through Original_Line_ID.
    - Restocked must be Boolean for return records.
    - Returned inventory COGS is reversed using the original sale's Cost_Price.
    - Tax and shipping are excluded.
    - AOV is net revenue divided by unique sale orders.
    - Monetary totals are rounded only when building the final result.

    The input DataFrame is never modified.
    """

    # STEP 1: CHECK INPUT TYPE
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")

    # STEP 2: CHECK DUPLICATE COLUMN NAMES
    if dataframe.columns.has_duplicates:
        raise ValueError("Dataset contains duplicate column names.")

    # STEP 3: CHECK REQUIRED COLUMNS
    missing_columns = sorted(
        METRIC_REQUIRED_COLUMNS - set(dataframe.columns)
    )

    if missing_columns:
        raise ValueError(
            f"Missing required metric columns: {missing_columns}"
        )

    # STEP 4: CHECK EMPTY DATASET
    if dataframe.empty:
        raise ValueError(
            "Cannot calculate sales metrics from an empty dataset."
        )

    # STEP 5: CHECK TRANSACTION TYPES
    transaction_types = dataframe["Transaction_Type"]

    if transaction_types.isna().any():
        raise ValueError("Transaction_Type contains missing values.")

    allowed_types = {"Sale", "Return"}

    invalid_types = (
        set(transaction_types.unique()) - allowed_types
    )

    if invalid_types:
        raise ValueError(
            "Transaction_Type must contain only 'Sale' and 'Return'. "
            "Validate the dataset before calculating metrics."
        )

    # STEP 6: VALIDATE LINE IDENTIFIERS
    normalized_line_ids = dataframe["Line_ID"].map(
        _normalize_identifier
    )

    if normalized_line_ids.isna().any():
        raise ValueError("Line_ID contains missing or empty values.")

    if normalized_line_ids.duplicated(keep=False).any():
        raise ValueError("Line_ID must be unique.")

    # STEP 7: COUNT UNIQUE SALES ORDERS
    sale_mask = transaction_types.eq("Sale")
    return_mask = transaction_types.eq("Return")

    total_orders = int(
        dataframe.loc[sale_mask, "Order_ID"].dropna().nunique()
    )

    # STEP 8: PREPARE ORIGINAL SALE COSTS
    # This mapping allows returns to use the original sale's cost,
    # even when a return appears before its sale in the file.
    sale_cost_by_line_id: dict[str, Decimal] = {}

    sale_positions = np.flatnonzero(sale_mask.to_numpy())

    for position in sale_positions:
        row_number = position + 2

        line_id = normalized_line_ids.iloc[position]

        original_line_id = _normalize_identifier(
            dataframe["Original_Line_ID"].iloc[position]
        )

        if original_line_id is not None:
            raise ValueError(
                "Sale records must not have an Original_Line_ID "
                f"at spreadsheet row {row_number}."
            )

        original_cost = _to_decimal(
            dataframe["Cost_Price"].iloc[position],
            "Cost_Price",
            row_number,
        )

        if original_cost < ZERO:
            raise ValueError(
                "Cost_Price cannot be negative "
                f"at spreadsheet row {row_number}."
            )

        sale_cost_by_line_id[line_id] = original_cost

    # STEP 9: INITIALIZE FINANCIAL TOTALS
    sales_gross = ZERO
    sales_discount = ZERO
    sales_cogs = ZERO

    gross_returns = ZERO
    return_discount = ZERO
    restocked_return_cost = ZERO

    # STEP 10: PROCESS TRANSACTION ROWS
    selected_data = dataframe.loc[:, METRIC_COLUMNS]

    rows = selected_data.itertuples(
        index=False,
        name=None,
    )

    for position, row in enumerate(rows, start=2):

        (
            line_id,
            original_line_id,
            transaction_type,
            raw_quantity,
            raw_unit_price,
            raw_cost_price,
            raw_discount,
            restocked,
        ) = row

        # Convert numeric values into Decimal.
        quantity = _to_decimal(
            raw_quantity,
            "Quantity",
            position,
        )

        unit_price = _to_decimal(
            raw_unit_price,
            "Unit_Price",
            position,
        )

        cost_price = _to_decimal(
            raw_cost_price,
            "Cost_Price",
            position,
        )

        discount = _to_decimal(
            raw_discount,
            "Discount_Amount",
            position,
        )

        # STEP 11: VALIDATE NUMERIC VALUES
        if quantity <= ZERO:
            raise ValueError(
                f"Quantity must be positive at spreadsheet row {position}."
            )

        if unit_price < ZERO or cost_price < ZERO:
            raise ValueError(
                "Unit_Price and Cost_Price cannot be negative "
                f"at spreadsheet row {position}."
            )

        line_gross = quantity * unit_price

        if discount < ZERO or discount > line_gross:
            raise ValueError(
                "Discount_Amount is outside the allowed range "
                f"at spreadsheet row {position}."
            )

        # STEP 12: PROCESS SALES
        if transaction_type == "Sale":

            sales_gross += line_gross
            sales_discount += discount
            sales_cogs += quantity * cost_price

        # STEP 13: PROCESS RETURNS
        elif transaction_type == "Return":

            if not isinstance(restocked, (bool, np.bool_)):
                raise ValueError(
                    "Return records must have a Boolean Restocked value "
                    f"at spreadsheet row {position}."
                )

            normalized_original_id = _normalize_identifier(
                original_line_id
            )

            if normalized_original_id is None:
                raise ValueError(
                    "Return records must reference an original sale "
                    f"at spreadsheet row {position}."
                )

            if normalized_original_id not in sale_cost_by_line_id:
                raise ValueError(
                    "Return references an original sale line that "
                    f"does not exist at spreadsheet row {position}."
                )

            gross_returns += line_gross
            return_discount += discount

            # Reverse COGS only when the returned item is restocked.
            # Use the original sale's cost price, not the return row's cost.
            if bool(restocked):
                original_unit_cost = sale_cost_by_line_id[
                    normalized_original_id
                ]

                restocked_return_cost += (
                    quantity * original_unit_cost
                )

    # STEP 14: CALCULATE REVENUE
    sales_revenue = sales_gross - sales_discount

    net_returns = gross_returns - return_discount

    net_revenue = sales_revenue - net_returns

    # STEP 15: CALCULATE NET COGS
    net_cogs = sales_cogs - restocked_return_cost

    # STEP 16: CALCULATE GROSS PROFIT
    gross_profit = net_revenue - net_cogs

    # STEP 17: CALCULATE NET AVERAGE ORDER VALUE
    average_order_value = (
        net_revenue / Decimal(total_orders)
        if total_orders > 0
        else None
    )

    # STEP 18: CALCULATE PROFIT MARGIN
    profit_margin = (
        gross_profit / net_revenue * Decimal("100")
        if net_revenue != ZERO
        else None
    )

    # STEP 19: BUILD FINAL METRICS
    metrics = {
        "currency": "PKR",

        "transaction_line_count": int(len(dataframe)),

        "sales_line_count": int(sale_mask.sum()),

        "return_line_count": int(return_mask.sum()),

        "total_orders": total_orders,

        "sales_gross": _money(sales_gross),

        "sales_discount": _money(sales_discount),

        "sales_revenue": _money(sales_revenue),

        "gross_returns": _money(gross_returns),

        "return_discount": _money(return_discount),

        "net_returns": _money(net_returns),

        "net_revenue": _money(net_revenue),

        "sales_cogs": _money(sales_cogs),

        "restocked_return_cost": _money(
            restocked_return_cost
        ),

        "net_cogs": _money(net_cogs),

        "gross_profit": _money(gross_profit),

        "profit_margin_percentage": (
            float(
                profit_margin.quantize(
                    FOUR_DECIMALS,
                    rounding=ROUND_HALF_UP,
                )
            )
            if profit_margin is not None
            else None
        ),

        "average_order_value": (
            _money(average_order_value)
            if average_order_value is not None
            else None
        ),
    }

    return metrics
