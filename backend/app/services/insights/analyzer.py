
"""Rule-based business insights for Nexus BI retail transactions."""

from __future__ import annotations

import numpy as np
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


def _calculate_net_revenue(dataframe: pd.DataFrame) -> pd.Series:
    """
    Calculate signed net revenue for each transaction line.

    Sales increase revenue.
    Returns reduce revenue.

    Formula:
        Line Revenue = Quantity * Unit Price - Discount
    """

    numeric_columns = [
        "Quantity",
        "Unit_Price",
        "Discount_Amount",
    ]

    numeric_data = {}

    for column in numeric_columns:

        values = pd.to_numeric(
            dataframe[column],
            errors="coerce",
        )

        if values.isna().any():
            raise ValueError(
                f"{column} contains missing or invalid numeric values."
            )

        if not np.isfinite(values.to_numpy(dtype=float)).all():
            raise ValueError(
                f"{column} contains non-finite numeric values."
            )

        numeric_data[column] = values

    quantity = numeric_data["Quantity"]
    unit_price = numeric_data["Unit_Price"]
    discount = numeric_data["Discount_Amount"]

    if (quantity <= 0).any():
        raise ValueError("Quantity must be positive.")

    if (unit_price < 0).any():
        raise ValueError("Unit_Price cannot be negative.")

    gross_revenue = quantity * unit_price

    if (discount < 0).any() or (discount > gross_revenue).any():
        raise ValueError(
            "Discount_Amount is outside the allowed range."
        )

    line_revenue = gross_revenue - discount

    # Returns reduce revenue.
    signed_revenue = line_revenue.where(
        dataframe["Transaction_Type"].eq("Sale"),
        -line_revenue,
    )

    return signed_revenue


def _top_performer(
    dataframe: pd.DataFrame,
    group_column: str,
    insight_type: str,
    title: str,
) -> dict | None:
    """
    Find the entity with the highest net revenue.

    Missing labels are grouped under 'Unspecified'.
    """

    grouped = (
        dataframe.groupby(
            group_column,
            dropna=False,
        )["Net_Revenue"]
        .sum()
        .sort_values(
            ascending=False,
            kind="stable",
        )
    )

    if grouped.empty:
        return None

    top_name = grouped.index[0]

    if pd.isna(top_name) or str(top_name).strip() == "":
        top_name = "Unspecified"

    top_revenue = float(grouped.iloc[0])

    return {
        "type": insight_type,
        "title": title,
        "message": (
            f"{top_name} generated the highest net revenue "
            f"among {group_column.replace('_', ' ').lower()} values: "
            f"PKR {top_revenue:,.2f}."
        ),
        "value": round(top_revenue, 2),
    }


def analyze_sales_insights(dataframe: pd.DataFrame) -> list:
    """
    Generate rule-based business insights from retail transactions.

    Insights:
    1. Top-performing product by net revenue.
    2. Best-performing category by net revenue.
    3. Best-performing region by net revenue.
    4. Unit return rate.
    5. Sales discount rate.

    Assumptions:
    - Dataset has passed Nexus BI data quality validation.
    - Each row represents one transaction line.
    - Quantity is positive for sales and returns.
    - Discount_Amount is the discount for that transaction line.
    - Returns reduce net revenue.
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
        raise ValueError(
            "No sales transactions found."
        )

    # STEP 3: CALCULATE SIGNED NET REVENUE
    df = dataframe.copy()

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
    total_sold_quantity = float(
        pd.to_numeric(sales["Quantity"]).sum()
    )

    total_returned_quantity = float(
        pd.to_numeric(returns["Quantity"]).sum()
    )

    return_rate = (
        total_returned_quantity / total_sold_quantity * 100
        if total_sold_quantity > 0
        else 0.0
    )

    insights.append({
        "type": "return_rate",
        "title": "Unit return rate",
        "message": (
            f"{return_rate:.2f}% of sold units were returned."
        ),
        "value": round(return_rate, 2),
    })

    # STEP 8: SALES DISCOUNT RATE
    sales_quantity = pd.to_numeric(sales["Quantity"])
    sales_unit_price = pd.to_numeric(sales["Unit_Price"])
    sales_discount = pd.to_numeric(sales["Discount_Amount"])

    sales_gross = float(
        (sales_quantity * sales_unit_price).sum()
    )

    total_discount = float(
        sales_discount.sum()
    )

    discount_rate = (
        total_discount / sales_gross * 100
        if sales_gross > 0
        else 0.0
    )

    insights.append({
        "type": "discount_rate",
        "title": "Sales discount rate",
        "message": (
            f"The business offered discounts equal to "
            f"{discount_rate:.2f}% of gross sales."
        ),
        "value": round(discount_rate, 2),
    })

    return insights
