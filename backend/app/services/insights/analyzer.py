
"""Rule-based business insights for Nexus BI retail transactions.

All financial calculations use Decimal to reduce floating-point errors.
The module remains independent of the full metrics calculator so it can
also analyze lightweight DataFrames.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

import pandas as pd


REQUIRED_COLUMNS = {
    "Transaction_Type",
    "Product_Name",
    "Category",
    "Region",
    "Quantity",
    "Unit_Price",
    "Discount_Amount",
}

ALLOWED_TRANSACTION_TYPES = {"Sale", "Return"}

ZERO = Decimal("0")
ONE_HUNDRED = Decimal("100")
MONEY_PLACES = Decimal("0.01")
RATE_PLACES = Decimal("0.01")


def _to_decimal(value: Any, column: str) -> Decimal:
    """Convert a numeric value to a finite Decimal."""

    try:
        if pd.isna(value) or isinstance(value, bool):
            raise ValueError

        result = Decimal(str(value))

    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(
            f"{column} contains missing or invalid numeric values."
        ) from None

    if not result.is_finite():
        raise ValueError(
            f"{column} contains non-finite numeric values."
        )

    return result


def _round_decimal(
    value: Decimal,
    places: Decimal = MONEY_PLACES,
) -> Decimal:
    """Round a Decimal using standard financial half-up rounding."""

    return value.quantize(
        places,
        rounding=ROUND_HALF_UP,
    )


def _validate_input(dataframe: pd.DataFrame) -> None:
    """Validate the input before generating business insights."""

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")

    if dataframe.empty:
        raise ValueError("Dataset is empty.")

    if dataframe.columns.has_duplicates:
        raise ValueError("Dataset contains duplicate column names.")

    missing_columns = sorted(
        REQUIRED_COLUMNS - set(dataframe.columns)
    )

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    if dataframe["Transaction_Type"].isna().any():
        raise ValueError(
            "Transaction_Type contains missing values."
        )

    invalid_types = (
        set(dataframe["Transaction_Type"].unique())
        - ALLOWED_TRANSACTION_TYPES
    )

    if invalid_types:
        raise ValueError(
            "Transaction_Type must contain only 'Sale' and 'Return'."
        )


def _calculate_net_revenue(
    dataframe: pd.DataFrame,
) -> pd.Series:
    """
    Calculate signed net revenue for each transaction line.

    Line revenue = Quantity * Unit_Price - Discount_Amount

    Sales increase revenue. Returns reduce revenue.
    """

    revenues = []

    for row in dataframe.itertuples(index=False):
        # Access by column name so column order does not matter.
        values = row._asdict()

        quantity = _to_decimal(
            values["Quantity"],
            "Quantity",
        )
        unit_price = _to_decimal(
            values["Unit_Price"],
            "Unit_Price",
        )
        discount = _to_decimal(
            values["Discount_Amount"],
            "Discount_Amount",
        )

        if quantity <= ZERO:
            raise ValueError("Quantity must be positive.")

        if unit_price < ZERO:
            raise ValueError("Unit_Price cannot be negative.")

        gross_revenue = quantity * unit_price

        if discount < ZERO or discount > gross_revenue:
            raise ValueError(
                "Discount_Amount is outside the allowed range."
            )

        line_revenue = gross_revenue - discount

        if values["Transaction_Type"] == "Return":
            line_revenue = -line_revenue

        revenues.append(line_revenue)

    return pd.Series(
        revenues,
        index=dataframe.index,
        dtype="object",
        name="Net_Revenue",
    )


def _normalize_label(value: Any) -> str:
    """Return a usable business label for grouping."""

    if pd.isna(value) or str(value).strip() == "":
        return "Unspecified"

    return str(value).strip()


def _top_performer(
    dataframe: pd.DataFrame,
    group_column: str,
    insight_type: str,
    title: str,
) -> dict | None:
    """
    Find the entity with the highest net revenue.

    Ties retain the order in which groups first appear in the dataset.
    Missing and blank labels are grouped under 'Unspecified'.
    """

    grouped_revenue: dict[str, Decimal] = {}

    for label, revenue in zip(
        dataframe[group_column],
        dataframe["Net_Revenue"],
    ):
        normalized_label = _normalize_label(label)

        if normalized_label not in grouped_revenue:
            grouped_revenue[normalized_label] = ZERO

        grouped_revenue[normalized_label] += revenue

    if not grouped_revenue:
        return None

    top_name, top_revenue = max(
        grouped_revenue.items(),
        key=lambda item: item[1],
    )

    rounded_revenue = _round_decimal(top_revenue)
    display_value = float(rounded_revenue)

    return {
        "type": insight_type,
        "title": title,
        "message": (
            f"{top_name} generated the highest net revenue "
            f"among {group_column.replace('_', ' ').lower()} values: "
            f"PKR {display_value:,.2f}."
        ),
        "value": display_value,
        "evidence": {
            "group_column": group_column,
            "group_value": top_name,
            "net_revenue": display_value,
            "currency": "PKR",
            "calculation": (
                "Sales line revenue minus returned line revenue; "
                "line revenue is quantity multiplied by unit price "
                "minus line discount."
            ),
            "ranking_basis": "net_revenue",
        },
        "recommendation": (
            "Review this result alongside unit sales, inventory "
            "availability and operating costs before making "
            "stock or investment decisions."
        ),
    }


def analyze_sales_insights(dataframe: pd.DataFrame) -> list[dict]:
    """
    Generate five rule-based business insights from retail transactions.

    Assumptions:
    - The dataset has passed Nexus BI data-quality validation.
    - Each row represents one transaction line.
    - Quantity is positive for sales and returns.
    - Discount_Amount is the discount for that transaction line.
    - Returns reduce net revenue.
    - Currency is PKR for the current Nexus BI retail dataset.

    Note:
    These insights measure net revenue, not profit.
    """

    # STEP 1: VALIDATE INPUT
    _validate_input(dataframe)

    # STEP 2: SEPARATE SALES AND RETURNS
    sales = dataframe.loc[
        dataframe["Transaction_Type"].eq("Sale")
    ]

    returns = dataframe.loc[
        dataframe["Transaction_Type"].eq("Return")
    ]

    if sales.empty:
        raise ValueError("No sales transactions found.")

    # STEP 3: CALCULATE SIGNED NET REVENUE
    df = dataframe.copy(deep=True)
    df["Net_Revenue"] = _calculate_net_revenue(dataframe)

    insights = []

    # STEP 4: TOP PRODUCT
    product_insight = _top_performer(
        dataframe=df,
        group_column="Product_Name",
        insight_type="top_product",
        title="Top product by net revenue",
    )

    if product_insight is not None:
        insights.append(product_insight)

    # STEP 5: TOP CATEGORY
    category_insight = _top_performer(
        dataframe=df,
        group_column="Category",
        insight_type="top_category",
        title="Top category by net revenue",
    )

    if category_insight is not None:
        insights.append(category_insight)

    # STEP 6: TOP REGION
    region_insight = _top_performer(
        dataframe=df,
        group_column="Region",
        insight_type="top_region",
        title="Top region by net revenue",
    )

    if region_insight is not None:
        insights.append(region_insight)

    # STEP 7: UNIT RETURN RATE
    total_sold_quantity = sum(
        (
            _to_decimal(value, "Quantity")
            for value in sales["Quantity"]
        ),
        ZERO,
    )

    total_returned_quantity = sum(
        (
            _to_decimal(value, "Quantity")
            for value in returns["Quantity"]
        ),
        ZERO,
    )

    return_rate = (
        total_returned_quantity / total_sold_quantity * ONE_HUNDRED
    )

    rounded_return_rate = _round_decimal(
        return_rate,
        RATE_PLACES,
    )

    return_rate_value = float(rounded_return_rate)

    insights.append({
        "type": "return_rate",
        "title": "Unit return rate",
        "message": (
            f"{return_rate_value:.2f}% of sold units were returned."
        ),
        "value": return_rate_value,
        "evidence": {
            "total_sold_quantity": float(total_sold_quantity),
            "total_returned_quantity": float(total_returned_quantity),
            "return_rate_percentage": return_rate_value,
            "calculation": (
                "Total returned quantity / total sold quantity * 100."
            ),
        },
        "recommendation": (
            "Monitor return patterns and investigate product-level "
            "reasons for returns before changing product or sales policies."
        ),
    })

    # STEP 8: SALES DISCOUNT RATE
    sales_gross = ZERO
    total_discount = ZERO

    for _, row in sales.iterrows():
        quantity = _to_decimal(row["Quantity"], "Quantity")
        unit_price = _to_decimal(row["Unit_Price"], "Unit_Price")
        discount = _to_decimal(
            row["Discount_Amount"],
            "Discount_Amount",
        )

        sales_gross += quantity * unit_price
        total_discount += discount

    discount_rate = (
        total_discount / sales_gross * ONE_HUNDRED
        if sales_gross > ZERO
        else ZERO
    )

    rounded_discount_rate = _round_decimal(
        discount_rate,
        RATE_PLACES,
    )

    discount_rate_value = float(rounded_discount_rate)

    insights.append({
        "type": "discount_rate",
        "title": "Sales discount rate",
        "message": (
            f"The business offered discounts equal to "
            f"{discount_rate_value:.2f}% of gross sales."
        ),
        "value": discount_rate_value,
        "evidence": {
            "gross_sales": float(_round_decimal(sales_gross)),
            "total_sales_discount": float(
                _round_decimal(total_discount)
            ),
            "discount_rate_percentage": discount_rate_value,
            "currency": "PKR",
            "calculation": (
                "Total sales discounts / gross sales * 100."
            ),
        },
        "recommendation": (
            "Review discounts by product and period to understand "
            "their effect on net revenue and sales performance."
        ),
    })

    return insights
