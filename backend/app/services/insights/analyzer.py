
"""Rule-based business insights for Nexus BI retail transactions.

Financial calculations use Decimal to reduce floating-point errors.
Profitability insights reuse results from the existing financial calculators.
"""

from __future__ import annotations

from decimal import (
    Decimal,
    DecimalException,
    InvalidOperation,
    ROUND_HALF_UP,
)
import math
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

ENTITY_PLURALS = {
    "product": "products",
    "category": "categories",
}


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
    """Round a Decimal using financial half-up rounding safely."""

    try:
        result = value.quantize(places, rounding=ROUND_HALF_UP)
    except DecimalException:
        raise ValueError(
            "Calculated result exceeds the supported numeric range."
        ) from None

    if not result.is_finite():
        raise ValueError(
            "Calculated result exceeds the supported numeric range."
        )

    return result


def _safe_float(
    value: Decimal,
    result_type: str,
    places: Decimal | None = None,
) -> float:
    """Convert a Decimal result into a finite float safely."""

    rounded = (
        _round_decimal(value, places)
        if places is not None
        else value
    )

    try:
        result = float(rounded)
    except (OverflowError, ValueError):
        raise ValueError(
            f"Calculated {result_type} exceeds the supported numeric range."
        ) from None

    if not rounded.is_finite() or not math.isfinite(result):
        raise ValueError(
            f"Calculated {result_type} exceeds the supported numeric range."
        )

    return result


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
    """Calculate signed net revenue for each transaction line."""

    revenues = []

    for row in dataframe.itertuples(index=False):
        values = row._asdict()

        quantity = _to_decimal(values["Quantity"], "Quantity")
        unit_price = _to_decimal(values["Unit_Price"], "Unit_Price")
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
    """Find the entity with the highest net revenue."""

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

    display_value = _safe_float(top_revenue, "net revenue", MONEY_PLACES)

    group_label = group_column.replace("_", " ").lower()

    return {
        "type": insight_type,
        "title": title,
        "message": (
            f"{top_name} generated the highest net revenue "
            f"among {group_label} values: "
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


def _validate_profitability_records(
    records: list[dict],
    entity_type: str,
) -> None:
    """Validate profitability records and their required identity fields."""

    if entity_type not in ENTITY_PLURALS:
        raise ValueError(
            f"Unsupported profitability entity type: {entity_type}"
        )

    if not isinstance(records, list):
        raise TypeError(
            f"{entity_type} profitability results must be a list."
        )

    if not records:
        raise ValueError(
            f"No {entity_type} profitability records were provided."
        )

    if entity_type == "product":
        required_fields = {
            "product_id",
            "product_name",
            "gross_profit",
        }
    else:
        required_fields = {
            "category",
            "gross_profit",
        }

    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise TypeError(
                f"{entity_type} profitability record {index} "
                "must be a dictionary."
            )

        missing = required_fields - set(record)

        if missing:
            raise ValueError(
                f"{entity_type} profitability record is missing fields: "
                f"{sorted(missing)}"
            )

        # Validate the financial value even before ranking or filtering.
        _to_decimal(record["gross_profit"], "gross_profit")


def _profitability_insight(
    records: list[dict],
    *,
    entity_type: str,
    insight_type: str,
    title: str,
    highest: bool,
) -> dict:
    """Create a most- or least-profitable insight from calculator results."""

    _validate_profitability_records(records, entity_type)

    selected = records[0]
    selected_profit = _to_decimal(
        selected["gross_profit"],
        "gross_profit",
    )

    # Keep the first record when two entities have equal gross profit.
    for record in records[1:]:
        profit = _to_decimal(
            record["gross_profit"],
            "gross_profit",
        )

        if (highest and profit > selected_profit) or (
            not highest and profit < selected_profit
        ):
            selected = record
            selected_profit = profit

    rounded_profit = _safe_float(selected_profit, "gross profit", MONEY_PLACES)

    if entity_type == "product":
        entity_name = str(selected["product_name"])
    else:
        entity_name = str(selected["category"])

    evidence = {
        "entity_type": entity_type,
        "gross_profit": rounded_profit,
        "currency": selected.get("currency", "PKR"),
        "ranking_basis": "gross_profit",
        "calculation": (
            "Gross profit from the Nexus BI profitability calculator. "
            "Returns and restocked return costs are handled by that calculator."
        ),
    }

    if entity_type == "product":
        evidence["product_id"] = str(selected["product_id"])
        evidence["product_name"] = entity_name
    else:
        evidence["category"] = entity_name

    direction = "highest" if highest else "lowest"
    plural_label = ENTITY_PLURALS[entity_type]

    return {
        "type": insight_type,
        "title": title,
        "message": (
            f"{entity_name} has the {direction} gross profit "
            f"among {plural_label}: PKR {rounded_profit:,.2f}."
        ),
        "value": rounded_profit,
        "evidence": evidence,
        "recommendation": (
            "Review sales volume, discounts, returns and cost structure "
            "to understand the factors behind this profitability result."
        ),
    }


def _loss_making_insight(
    records: list[dict],
    *,
    entity_type: str,
    insight_type: str,
    title: str,
) -> dict:
    """Create an insight listing entities with negative gross profit."""

    _validate_profitability_records(records, entity_type)

    loss_making = []

    for record in records:
        gross_profit = _to_decimal(
            record["gross_profit"],
            "gross_profit",
        )

        if gross_profit < ZERO:
            item = {
                "gross_profit": _safe_float(gross_profit, "gross profit", MONEY_PLACES),
                "currency": record.get("currency", "PKR"),
            }

            if entity_type == "product":
                item["product_id"] = str(record["product_id"])
                item["product_name"] = str(record["product_name"])
            else:
                item["category"] = str(record["category"])

            loss_making.append(item)

    count = len(loss_making)
    plural_label = ENTITY_PLURALS[entity_type]
    singular_label = entity_type

    if count:
        verb = "has" if count == 1 else "have"
        label = singular_label if count == 1 else plural_label

        message = (
            f"{count} {label} {verb} negative gross profit."
        )

        recommendation = (
            "Investigate the listed items' pricing, discounts, return costs "
            "and cost prices before deciding whether corrective action is needed."
        )
    else:
        message = (
            f"No {plural_label} have negative gross profit."
        )

        recommendation = (
            "Continue monitoring item-level profitability to identify "
            "loss-making products or categories early."
        )

    return {
        "type": insight_type,
        "title": title,
        "message": message,
        "value": float(count),
        "evidence": {
            "entity_type": entity_type,
            "loss_making_count": count,
            "entities": loss_making,
            "ranking_basis": "gross_profit_below_zero",
            "currency": "PKR",
        },
        "recommendation": recommendation,
    }


def analyze_sales_insights(
    dataframe: pd.DataFrame,
    product_profitability: list[dict] | None = None,
    category_profitability: list[dict] | None = None,
) -> list[dict]:
    """
    Generate five revenue insights and, when profitability results are
    supplied, six additional profitability insights.

    Profitability results must come from Nexus BI's existing calculators.
    """

    _validate_input(dataframe)

    sales = dataframe.loc[
        dataframe["Transaction_Type"].eq("Sale")
    ]

    returns = dataframe.loc[
        dataframe["Transaction_Type"].eq("Return")
    ]

    if sales.empty:
        raise ValueError("No sales transactions found.")

    df = dataframe.copy(deep=True)
    df["Net_Revenue"] = _calculate_net_revenue(dataframe)

    insights = []

    # 1. Top product by net revenue.
    product_insight = _top_performer(
        dataframe=df,
        group_column="Product_Name",
        insight_type="top_product",
        title="Top product by net revenue",
    )

    if product_insight is not None:
        insights.append(product_insight)

    # 2. Top category by net revenue.
    category_insight = _top_performer(
        dataframe=df,
        group_column="Category",
        insight_type="top_category",
        title="Top category by net revenue",
    )

    if category_insight is not None:
        insights.append(category_insight)

    # 3. Top region by net revenue.
    region_insight = _top_performer(
        dataframe=df,
        group_column="Region",
        insight_type="top_region",
        title="Top region by net revenue",
    )

    if region_insight is not None:
        insights.append(region_insight)

    # 4. Unit return rate.
    total_sold_quantity = sum(
        (_to_decimal(value, "Quantity") for value in sales["Quantity"]),
        ZERO,
    )

    total_returned_quantity = sum(
        (_to_decimal(value, "Quantity") for value in returns["Quantity"]),
        ZERO,
    )

    try:
        return_rate = (
            total_returned_quantity / total_sold_quantity * ONE_HUNDRED
        )
    except DecimalException:
        raise ValueError(
            "Calculated return rate exceeds the supported numeric range."
        ) from None

    return_rate_value = _safe_float(
        return_rate,
        "return rate",
        RATE_PLACES,
    )

    insights.append({
        "type": "return_rate",
        "title": "Unit return rate",
        "message": (
            f"{return_rate_value:.2f}% of sold units were returned."
        ),
        "value": return_rate_value,
        "evidence": {
            "total_sold_quantity": _safe_float(total_sold_quantity, "sold quantity"),
            "total_returned_quantity": _safe_float(total_returned_quantity, "returned quantity"),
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

    # 5. Sales discount rate.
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

    try:
        discount_rate = (
            total_discount / sales_gross * ONE_HUNDRED
            if sales_gross > ZERO
            else ZERO
        )
    except DecimalException:
        raise ValueError(
            "Calculated discount rate exceeds the supported numeric range."
        ) from None

    discount_rate_value = _safe_float(
        discount_rate,
        "discount rate",
        RATE_PLACES,
    )

    insights.append({
        "type": "discount_rate",
        "title": "Sales discount rate",
        "message": (
            f"The business offered discounts equal to "
            f"{discount_rate_value:.2f}% of gross sales."
        ),
        "value": discount_rate_value,
        "evidence": {
            "gross_sales": _safe_float(sales_gross, "gross sales", MONEY_PLACES),
            "total_sales_discount": _safe_float(
                total_discount,
                "total sales discount",
                MONEY_PLACES,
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

    # Standalone compatibility: without calculator results,
    # return the original five insights.
    if product_profitability is None and category_profitability is None:
        return insights

    if product_profitability is None or category_profitability is None:
        raise ValueError(
            "Both product_profitability and category_profitability "
            "must be supplied together."
        )

    # 6. Most profitable product.
    insights.append(_profitability_insight(
        product_profitability,
        entity_type="product",
        insight_type="most_profitable_product",
        title="Most profitable product",
        highest=True,
    ))

    # 7. Least profitable product.
    insights.append(_profitability_insight(
        product_profitability,
        entity_type="product",
        insight_type="least_profitable_product",
        title="Least profitable product",
        highest=False,
    ))

    # 8. Most profitable category.
    insights.append(_profitability_insight(
        category_profitability,
        entity_type="category",
        insight_type="most_profitable_category",
        title="Most profitable category",
        highest=True,
    ))

    # 9. Least profitable category.
    insights.append(_profitability_insight(
        category_profitability,
        entity_type="category",
        insight_type="least_profitable_category",
        title="Least profitable category",
        highest=False,
    ))

    # 10. Loss-making products.
    insights.append(_loss_making_insight(
        product_profitability,
        entity_type="product",
        insight_type="loss_making_products",
        title="Loss-making products",
    ))

    # 11. Loss-making categories.
    insights.append(_loss_making_insight(
        category_profitability,
        entity_type="category",
        insight_type="loss_making_categories",
        title="Loss-making categories",
    ))

    return insights
