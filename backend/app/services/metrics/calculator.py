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


def _safe_float(
    value: Decimal,
    result_type: str,
    precision: Decimal | None = None,
) -> float:
    """Convert a Decimal result to a finite float safely."""
    try:
        if not value.is_finite():
            raise ValueError

        if precision is not None:
            value = value.quantize(precision, rounding=ROUND_HALF_UP)

        result = float(value)
    except (InvalidOperation, OverflowError, ValueError):
        raise ValueError(
            f"Calculated {result_type} exceeds the supported numeric range."
        ) from None

    if not np.isfinite(result):
        raise ValueError(
            f"Calculated {result_type} exceeds the supported numeric range."
        )

    return result


def _money(value: Decimal) -> float:
    """Round a monetary result to two decimal places safely."""
    try:
        rounded = value.quantize(CENT, rounding=ROUND_HALF_UP)
        result = float(rounded)
    except (InvalidOperation, OverflowError, ValueError):
        raise ValueError(
            "Calculated monetary value exceeds the supported numeric range."
        ) from None

    if not np.isfinite(result):
        raise ValueError(
            "Calculated monetary value exceeds the supported numeric range."
        )

    return result


def _normalize_identifier(value) -> str | None:
    """Normalize an identifier for matching sale and return lines."""
    if pd.isna(value):
        return None

    normalized = str(value).strip()
    return normalized if normalized else None


def _validate_quantity_not_exceeded(
    returned_quantity_by_line_id: dict[str, Decimal],
    original_quantity_by_line_id: dict[str, Decimal],
    original_line_id: str,
    return_quantity: Decimal,
    row_number: int,
) -> None:
    """Reject returns whose cumulative quantity exceeds the original sale."""
    previously_returned = returned_quantity_by_line_id.get(
        original_line_id,
        ZERO,
    )
    cumulative_returned = previously_returned + return_quantity
    original_quantity = original_quantity_by_line_id[original_line_id]

    if cumulative_returned > original_quantity:
        raise ValueError(
            "Returned quantity exceeds original sale quantity "
            f"for Line_ID '{original_line_id}' "
            f"at spreadsheet row {row_number}."
        )

    returned_quantity_by_line_id[original_line_id] = cumulative_returned


def calculate_sales_metrics(dataframe: pd.DataFrame) -> dict:
    """
    Calculate core retail financial and quantity metrics.

    Assumptions:
    - Each row represents one transaction line.
    - Transaction_Type is Sale or Return.
    - Quantity is positive for sales and returns.
    - Discount_Amount is the total discount per line.
    - Returns reference an existing original sale through Original_Line_ID.
    - Restocked must be Boolean for return records.
    - Returned inventory COGS is reversed using the original sale's Cost_Price.
    - A return's cumulative quantity cannot exceed its original sale quantity.
    - Tax and shipping are excluded.
    - AOV is net revenue divided by unique sale orders.
    - Return rate uses returned quantity divided by sold quantity.
    - Discount rate uses sales discount divided by gross sales.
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
    missing_columns = sorted(METRIC_REQUIRED_COLUMNS - set(dataframe.columns))
    if missing_columns:
        raise ValueError(f"Missing required metric columns: {missing_columns}")

    # STEP 4: CHECK EMPTY DATASET
    if dataframe.empty:
        raise ValueError("Cannot calculate sales metrics from an empty dataset.")

    # STEP 5: CHECK TRANSACTION TYPES
    transaction_types = dataframe["Transaction_Type"]
    if transaction_types.isna().any():
        raise ValueError("Transaction_Type contains missing values.")

    allowed_types = {"Sale", "Return"}
    invalid_types = set(transaction_types.unique()) - allowed_types
    if invalid_types:
        raise ValueError(
            "Transaction_Type must contain only 'Sale' and 'Return'. "
            "Validate the dataset before calculating metrics."
        )

    # STEP 6: VALIDATE LINE IDENTIFIERS
    normalized_line_ids = dataframe["Line_ID"].map(_normalize_identifier)
    if normalized_line_ids.isna().any():
        raise ValueError("Line_ID contains missing or empty values.")
    if normalized_line_ids.duplicated(keep=False).any():
        raise ValueError("Line_ID must be unique.")

    # STEP 7: COUNT UNIQUE SALES ORDERS
    sale_mask = transaction_types.eq("Sale")
    return_mask = transaction_types.eq("Return")

    sale_order_ids = dataframe.loc[sale_mask, "Order_ID"].map(
        _normalize_identifier
    )
    if sale_order_ids.isna().any():
        raise ValueError("Sale records must have a valid Order_ID.")

    total_orders = int(sale_order_ids.nunique())

    # STEP 8: PREPARE ORIGINAL SALE COSTS AND QUANTITIES
    # This supports returns that appear before their original sale.
    sale_cost_by_line_id: dict[str, Decimal] = {}
    sale_quantity_by_line_id: dict[str, Decimal] = {}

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

        original_quantity = _to_decimal(
            dataframe["Quantity"].iloc[position],
            "Quantity",
            row_number,
        )
        if original_quantity <= ZERO:
            raise ValueError(
                "Quantity must be positive "
                f"at spreadsheet row {row_number}."
            )

        sale_cost_by_line_id[line_id] = original_cost
        sale_quantity_by_line_id[line_id] = original_quantity

    # STEP 9: INITIALIZE FINANCIAL AND QUANTITY TOTALS
    sales_gross = ZERO
    sales_discount = ZERO
    sales_cogs = ZERO

    gross_returns = ZERO
    return_discount = ZERO
    restocked_return_cost = ZERO

    quantity_sold = ZERO
    quantity_returned = ZERO

    # Track cumulative returns for each original sale line.
    returned_quantity_by_line_id: dict[str, Decimal] = {}

    # STEP 10: PROCESS TRANSACTION ROWS
    selected_data = dataframe.loc[:, METRIC_COLUMNS]
    rows = selected_data.itertuples(index=False, name=None)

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

        quantity = _to_decimal(raw_quantity, "Quantity", position)
        unit_price = _to_decimal(raw_unit_price, "Unit_Price", position)
        cost_price = _to_decimal(raw_cost_price, "Cost_Price", position)
        discount = _to_decimal(raw_discount, "Discount_Amount", position)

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
            quantity_sold += quantity

        # STEP 13: PROCESS RETURNS
        elif transaction_type == "Return":
            if not isinstance(restocked, (bool, np.bool_)):
                raise ValueError(
                    "Return records must have a Boolean Restocked value "
                    f"at spreadsheet row {position}."
                )

            normalized_original_id = _normalize_identifier(original_line_id)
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

            _validate_quantity_not_exceeded(
                returned_quantity_by_line_id,
                sale_quantity_by_line_id,
                normalized_original_id,
                quantity,
                position,
            )

            gross_returns += line_gross
            return_discount += discount
            quantity_returned += quantity

            # Reverse COGS only when the returned item is restocked.
            if bool(restocked):
                original_unit_cost = sale_cost_by_line_id[
                    normalized_original_id
                ]
                restocked_return_cost += quantity * original_unit_cost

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
        net_revenue / Decimal(total_orders) if total_orders > 0 else None
    )

    # STEP 18: CALCULATE PROFIT MARGIN
    profit_margin = (
        gross_profit / net_revenue * Decimal("100")
        if net_revenue > ZERO
        else None
    )

    # STEP 19: CALCULATE QUANTITY AND DISCOUNT KPIs
    net_quantity_sold = quantity_sold - quantity_returned
    return_rate = (
        quantity_returned / quantity_sold * Decimal("100")
        if quantity_sold != ZERO
        else None
    )
    discount_rate = (
        sales_discount / sales_gross * Decimal("100")
        if sales_gross != ZERO
        else None
    )

    # STEP 20: BUILD FINAL METRICS
    return {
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
        "restocked_return_cost": _money(restocked_return_cost),
        "net_cogs": _money(net_cogs),
        "gross_profit": _money(gross_profit),
        "quantity_sold": _safe_float(quantity_sold, "quantity"),
        "quantity_returned": _safe_float(quantity_returned, "quantity"),
        "net_quantity_sold": _safe_float(net_quantity_sold, "quantity"),
        "return_rate_percentage": (
            _safe_float(return_rate, "percentage", FOUR_DECIMALS)
            if return_rate is not None
            else None
        ),
        "discount_rate_percentage": (
            _safe_float(discount_rate, "percentage", FOUR_DECIMALS)
            if discount_rate is not None
            else None
        ),
        "profit_margin_percentage": (
            _safe_float(profit_margin, "percentage", FOUR_DECIMALS)
            if profit_margin is not None
            else None
        ),
        "average_order_value": (
            _money(average_order_value)
            if average_order_value is not None
            else None
        ),
    }


def calculate_product_profitability(dataframe: pd.DataFrame) -> list[dict]:
    """
    Calculate financial profitability separately for each product.

    Products are grouped by Product_ID, not Product_Name.
    Returns are attributed to the original sale's product using
    Original_Line_ID. Restocked return COGS uses the original sale's
    Cost_Price. Cumulative returns cannot exceed the original sale quantity.

    The input DataFrame is never modified.
    """

    # STEP 1: CHECK INPUT TYPE
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")

    # STEP 2: CHECK DUPLICATE COLUMN NAMES
    if dataframe.columns.has_duplicates:
        raise ValueError("Dataset contains duplicate column names.")

    # STEP 3: CHECK REQUIRED COLUMNS
    required_columns = METRIC_REQUIRED_COLUMNS | {"Product_ID", "Product_Name"}
    missing_columns = sorted(required_columns - set(dataframe.columns))
    if missing_columns:
        raise ValueError(
            f"Missing required product profitability columns: {missing_columns}"
        )

    # STEP 4: CHECK EMPTY DATASET
    if dataframe.empty:
        raise ValueError(
            "Cannot calculate product profitability from an empty dataset."
        )

    # STEP 5: CHECK TRANSACTION TYPES
    transaction_types = dataframe["Transaction_Type"]
    if transaction_types.isna().any():
        raise ValueError("Transaction_Type contains missing values.")

    allowed_types = {"Sale", "Return"}
    invalid_types = set(transaction_types.unique()) - allowed_types
    if invalid_types:
        raise ValueError(
            "Transaction_Type must contain only 'Sale' and 'Return'."
        )

    # STEP 6: VALIDATE LINE IDENTIFIERS
    normalized_line_ids = dataframe["Line_ID"].map(_normalize_identifier)
    if normalized_line_ids.isna().any():
        raise ValueError("Line_ID contains missing or empty values.")
    if normalized_line_ids.duplicated(keep=False).any():
        raise ValueError("Line_ID must be unique.")

    # STEP 7: PREPARE ORIGINAL SALE INFORMATION
    sale_information_by_line_id: dict[str, dict] = {}
    sale_positions = np.flatnonzero(transaction_types.eq("Sale").to_numpy())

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

        product_id = _normalize_identifier(
            dataframe["Product_ID"].iloc[position]
        )
        if product_id is None:
            raise ValueError(
                "Sale records must have a valid Product_ID "
                f"at spreadsheet row {row_number}."
            )

        raw_product_name = dataframe["Product_Name"].iloc[position]
        if pd.isna(raw_product_name) or not str(raw_product_name).strip():
            raise ValueError(
                "Sale records must have a valid Product_Name "
                f"at spreadsheet row {row_number}."
            )
        product_name = str(raw_product_name).strip()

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

        original_quantity = _to_decimal(
            dataframe["Quantity"].iloc[position],
            "Quantity",
            row_number,
        )
        if original_quantity <= ZERO:
            raise ValueError(
                "Quantity must be positive "
                f"at spreadsheet row {row_number}."
            )

        sale_information_by_line_id[line_id] = {
            "product_id": product_id,
            "product_name": product_name,
            "cost_price": original_cost,
            "quantity": original_quantity,
        }

    # STEP 8: INITIALIZE PRODUCT TOTALS
    product_totals: dict[str, dict] = {}
    returned_quantity_by_line_id: dict[str, Decimal] = {}

    def get_product_totals(product_id: str, product_name: str) -> dict:
        """Create or retrieve the financial totals for one product."""
        if product_id not in product_totals:
            product_totals[product_id] = {
                "product_id": product_id,
                "product_name": product_name,
                "sales_line_count": 0,
                "return_line_count": 0,
                "quantity_sold": ZERO,
                "quantity_returned": ZERO,
                "sales_gross": ZERO,
                "sales_discount": ZERO,
                "gross_returns": ZERO,
                "return_discount": ZERO,
                "sales_cogs": ZERO,
                "restocked_return_cost": ZERO,
            }
        return product_totals[product_id]

    # STEP 9: PROCESS TRANSACTION ROWS
    selected_columns = [
        "Original_Line_ID",
        "Transaction_Type",
        "Quantity",
        "Unit_Price",
        "Cost_Price",
        "Discount_Amount",
        "Restocked",
        "Product_ID",
        "Product_Name",
    ]
    rows = dataframe.loc[:, selected_columns].itertuples(
        index=False,
        name=None,
    )

    for row_number, row in enumerate(rows, start=2):
        (
            original_line_id,
            transaction_type,
            raw_quantity,
            raw_unit_price,
            raw_cost_price,
            raw_discount,
            restocked,
            raw_product_id,
            raw_product_name,
        ) = row

        # STEP 10: VALIDATE NUMERIC VALUES
        quantity = _to_decimal(raw_quantity, "Quantity", row_number)
        unit_price = _to_decimal(raw_unit_price, "Unit_Price", row_number)
        cost_price = _to_decimal(raw_cost_price, "Cost_Price", row_number)
        discount = _to_decimal(raw_discount, "Discount_Amount", row_number)

        if quantity <= ZERO:
            raise ValueError(
                f"Quantity must be positive at spreadsheet row {row_number}."
            )
        if unit_price < ZERO or cost_price < ZERO:
            raise ValueError(
                "Unit_Price and Cost_Price cannot be negative "
                f"at spreadsheet row {row_number}."
            )

        line_gross = quantity * unit_price
        if discount < ZERO or discount > line_gross:
            raise ValueError(
                "Discount_Amount is outside the allowed range "
                f"at spreadsheet row {row_number}."
            )

        # STEP 11: PROCESS SALES
        if transaction_type == "Sale":
            product_id = _normalize_identifier(raw_product_id)
            if product_id is None:
                raise ValueError(
                    "Sale records must have a valid Product_ID "
                    f"at spreadsheet row {row_number}."
                )

            product_name = str(raw_product_name).strip()
            product = get_product_totals(product_id, product_name)

            product["sales_line_count"] += 1
            product["quantity_sold"] += quantity
            product["sales_gross"] += line_gross
            product["sales_discount"] += discount
            product["sales_cogs"] += quantity * cost_price

        # STEP 12: PROCESS RETURNS
        elif transaction_type == "Return":
            if not isinstance(restocked, (bool, np.bool_)):
                raise ValueError(
                    "Return records must have a Boolean Restocked value "
                    f"at spreadsheet row {row_number}."
                )

            normalized_original_id = _normalize_identifier(original_line_id)
            if normalized_original_id is None:
                raise ValueError(
                    "Return records must reference an original sale "
                    f"at spreadsheet row {row_number}."
                )

            original_sale = sale_information_by_line_id.get(
                normalized_original_id
            )
            if original_sale is None:
                raise ValueError(
                    "Return references an original sale line that "
                    f"does not exist at spreadsheet row {row_number}."
                )

            return_product_id = _normalize_identifier(raw_product_id)
            if return_product_id != original_sale["product_id"]:
                raise ValueError(
                    "Return Product_ID must match the original sale's "
                    f"Product_ID at spreadsheet row {row_number}."
                )

            _validate_quantity_not_exceeded(
                returned_quantity_by_line_id,
                {
                    normalized_original_id: original_sale["quantity"],
                },
                normalized_original_id,
                quantity,
                row_number,
            )

            product = get_product_totals(
                original_sale["product_id"],
                original_sale["product_name"],
            )
            product["return_line_count"] += 1
            product["quantity_returned"] += quantity
            product["gross_returns"] += line_gross
            product["return_discount"] += discount

            if bool(restocked):
                product["restocked_return_cost"] += (
                    quantity * original_sale["cost_price"]
                )

    # STEP 13: CALCULATE PROFITABILITY FOR EACH PRODUCT
    results = []
    for product in product_totals.values():
        sales_revenue = product["sales_gross"] - product["sales_discount"]
        net_returns = product["gross_returns"] - product["return_discount"]
        net_revenue = sales_revenue - net_returns
        net_cogs = product["sales_cogs"] - product["restocked_return_cost"]
        gross_profit = net_revenue - net_cogs

        if net_revenue > ZERO:
            margin = gross_profit / net_revenue * Decimal("100")
            margin = _safe_float(margin, "percentage", FOUR_DECIMALS)
        else:
            margin = None

        results.append({
            "product_id": product["product_id"],
            "product_name": product["product_name"],
            "currency": "PKR",
            "sales_line_count": product["sales_line_count"],
            "return_line_count": product["return_line_count"],
            "quantity_sold": _safe_float(product["quantity_sold"], "quantity"),
            "quantity_returned": _safe_float(product["quantity_returned"], "quantity"),
            "sales_gross": _money(product["sales_gross"]),
            "sales_discount": _money(product["sales_discount"]),
            "sales_revenue": _money(sales_revenue),
            "gross_returns": _money(product["gross_returns"]),
            "return_discount": _money(product["return_discount"]),
            "net_returns": _money(net_returns),
            "net_revenue": _money(net_revenue),
            "sales_cogs": _money(product["sales_cogs"]),
            "restocked_return_cost": _money(
                product["restocked_return_cost"]
            ),
            "net_cogs": _money(net_cogs),
            "gross_profit": _money(gross_profit),
            "gross_profit_margin_percentage": margin,
        })

    # Rank products by gross profit, highest first.
    results.sort(
        key=lambda item: item["gross_profit"],
        reverse=True,
    )

    return results


def calculate_category_profitability(dataframe: pd.DataFrame) -> list[dict]:
    """
    Calculate financial profitability separately for each category.

    Returns are attributed to the original sale's category.
    Restocked return COGS uses the original sale's Cost_Price.
    Cumulative returns cannot exceed the original sale quantity.

    The input DataFrame is never modified.
    """

    # STEP 1: CHECK INPUT
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")

    if dataframe.columns.has_duplicates:
        raise ValueError("Dataset contains duplicate column names.")

    required_columns = METRIC_REQUIRED_COLUMNS | {"Category"}
    missing_columns = sorted(required_columns - set(dataframe.columns))
    if missing_columns:
        raise ValueError(
            f"Missing required category profitability columns: {missing_columns}"
        )

    if dataframe.empty:
        raise ValueError(
            "Cannot calculate category profitability from an empty dataset."
        )

    transaction_types = dataframe["Transaction_Type"]
    if transaction_types.isna().any():
        raise ValueError("Transaction_Type contains missing values.")

    allowed_types = {"Sale", "Return"}
    invalid_types = set(transaction_types.unique()) - allowed_types
    if invalid_types:
        raise ValueError(
            "Transaction_Type must contain only 'Sale' and 'Return'."
        )

    # STEP 2: VALIDATE LINE IDENTIFIERS
    normalized_line_ids = dataframe["Line_ID"].map(_normalize_identifier)
    if normalized_line_ids.isna().any():
        raise ValueError("Line_ID contains missing or empty values.")
    if normalized_line_ids.duplicated(keep=False).any():
        raise ValueError("Line_ID must be unique.")

    # STEP 3: BUILD ORIGINAL SALE LOOKUP
    sale_information_by_line_id: dict[str, dict] = {}
    sale_positions = np.flatnonzero(transaction_types.eq("Sale").to_numpy())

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

        raw_category = dataframe["Category"].iloc[position]
        if pd.isna(raw_category) or not str(raw_category).strip():
            raise ValueError(
                "Sale records must have a valid Category "
                f"at spreadsheet row {row_number}."
            )
        category = str(raw_category).strip()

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

        original_quantity = _to_decimal(
            dataframe["Quantity"].iloc[position],
            "Quantity",
            row_number,
        )
        if original_quantity <= ZERO:
            raise ValueError(
                "Quantity must be positive "
                f"at spreadsheet row {row_number}."
            )

        sale_information_by_line_id[line_id] = {
            "category": category,
            "cost_price": original_cost,
            "quantity": original_quantity,
        }

    # STEP 4: INITIALIZE CATEGORY TOTALS
    category_totals: dict[str, dict] = {}
    returned_quantity_by_line_id: dict[str, Decimal] = {}

    def get_category_totals(category: str) -> dict:
        if category not in category_totals:
            category_totals[category] = {
                "category": category,
                "sales_line_count": 0,
                "return_line_count": 0,
                "quantity_sold": ZERO,
                "quantity_returned": ZERO,
                "sales_gross": ZERO,
                "sales_discount": ZERO,
                "gross_returns": ZERO,
                "return_discount": ZERO,
                "sales_cogs": ZERO,
                "restocked_return_cost": ZERO,
            }
        return category_totals[category]

    # STEP 5: PROCESS TRANSACTIONS
    selected_columns = [
        "Original_Line_ID",
        "Transaction_Type",
        "Quantity",
        "Unit_Price",
        "Cost_Price",
        "Discount_Amount",
        "Restocked",
        "Category",
    ]
    rows = dataframe.loc[:, selected_columns].itertuples(
        index=False,
        name=None,
    )

    for row_number, row in enumerate(rows, start=2):
        (
            original_line_id,
            transaction_type,
            raw_quantity,
            raw_unit_price,
            raw_cost_price,
            raw_discount,
            restocked,
            raw_category,
        ) = row

        quantity = _to_decimal(raw_quantity, "Quantity", row_number)
        unit_price = _to_decimal(raw_unit_price, "Unit_Price", row_number)
        cost_price = _to_decimal(raw_cost_price, "Cost_Price", row_number)
        discount = _to_decimal(raw_discount, "Discount_Amount", row_number)

        if quantity <= ZERO:
            raise ValueError(
                f"Quantity must be positive at spreadsheet row {row_number}."
            )
        if unit_price < ZERO or cost_price < ZERO:
            raise ValueError(
                "Unit_Price and Cost_Price cannot be negative "
                f"at spreadsheet row {row_number}."
            )

        line_gross = quantity * unit_price
        if discount < ZERO or discount > line_gross:
            raise ValueError(
                "Discount_Amount is outside the allowed range "
                f"at spreadsheet row {row_number}."
            )

        # PROCESS SALE
        if transaction_type == "Sale":
            category = str(raw_category).strip()
            totals = get_category_totals(category)
            totals["sales_line_count"] += 1
            totals["quantity_sold"] += quantity
            totals["sales_gross"] += line_gross
            totals["sales_discount"] += discount
            totals["sales_cogs"] += quantity * cost_price

        # PROCESS RETURN
        elif transaction_type == "Return":
            if not isinstance(restocked, (bool, np.bool_)):
                raise ValueError(
                    "Return records must have a Boolean Restocked value "
                    f"at spreadsheet row {row_number}."
                )

            normalized_original_id = _normalize_identifier(original_line_id)
            if normalized_original_id is None:
                raise ValueError(
                    "Return records must reference an original sale "
                    f"at spreadsheet row {row_number}."
                )

            original_sale = sale_information_by_line_id.get(
                normalized_original_id
            )
            if original_sale is None:
                raise ValueError(
                    "Return references an original sale line that "
                    f"does not exist at spreadsheet row {row_number}."
                )

            return_category = _normalize_identifier(raw_category)
            if return_category != original_sale["category"]:
                raise ValueError(
                    "Return Category must match the original sale's "
                    f"Category at spreadsheet row {row_number}."
                )

            _validate_quantity_not_exceeded(
                returned_quantity_by_line_id,
                {
                    normalized_original_id: original_sale["quantity"],
                },
                normalized_original_id,
                quantity,
                row_number,
            )

            # Attribute the return to the original sale's category.
            totals = get_category_totals(original_sale["category"])
            totals["return_line_count"] += 1
            totals["quantity_returned"] += quantity
            totals["gross_returns"] += line_gross
            totals["return_discount"] += discount

            if bool(restocked):
                totals["restocked_return_cost"] += (
                    quantity * original_sale["cost_price"]
                )

    # STEP 6: CALCULATE CATEGORY PROFITABILITY
    results = []
    for category in category_totals.values():
        sales_revenue = category["sales_gross"] - category["sales_discount"]
        net_returns = category["gross_returns"] - category["return_discount"]
        net_revenue = sales_revenue - net_returns
        net_cogs = category["sales_cogs"] - category["restocked_return_cost"]
        gross_profit = net_revenue - net_cogs

        if net_revenue > ZERO:
            margin = gross_profit / net_revenue * Decimal("100")
            margin = _safe_float(margin, "percentage", FOUR_DECIMALS)
        else:
            margin = None

        results.append({
            "category": category["category"],
            "currency": "PKR",
            "sales_line_count": category["sales_line_count"],
            "return_line_count": category["return_line_count"],
            "quantity_sold": _safe_float(category["quantity_sold"], "quantity"),
            "quantity_returned": _safe_float(category["quantity_returned"], "quantity"),
            "sales_gross": _money(category["sales_gross"]),
            "sales_discount": _money(category["sales_discount"]),
            "sales_revenue": _money(sales_revenue),
            "gross_returns": _money(category["gross_returns"]),
            "return_discount": _money(category["return_discount"]),
            "net_returns": _money(net_returns),
            "net_revenue": _money(net_revenue),
            "sales_cogs": _money(category["sales_cogs"]),
            "restocked_return_cost": _money(
                category["restocked_return_cost"]
            ),
            "net_cogs": _money(net_cogs),
            "gross_profit": _money(gross_profit),
            "gross_profit_margin_percentage": margin,
        })

    return results
