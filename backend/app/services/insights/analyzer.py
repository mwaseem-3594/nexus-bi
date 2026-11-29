
import pandas as pd


def analyze_sales_insights(dataframe: pd.DataFrame) -> list:
    """
    Generate rule-based business insights from retail transactions.

    Assumption:
    The dataset has already passed data quality validation.
    """

    required_columns = [
        "Transaction_Type",
        "Product_Name",
        "Category",
        "Region",
        "Quantity",
        "Unit_Price",
        "Discount_Amount",
    ]

    missing_columns = [
        column for column in required_columns
        if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    if dataframe.empty:
        raise ValueError("Dataset is empty.")

    df = dataframe.copy()

    # Separate sales and returns
    sales = df[df["Transaction_Type"] == "Sale"].copy()
    returns = df[df["Transaction_Type"] == "Return"].copy()

    if sales.empty:
        raise ValueError("No sales transactions found.")

    # Calculate signed revenue:
    # Sales increase revenue; returns reduce revenue.
    df["Net_Revenue"] = (
        df["Quantity"] * df["Unit_Price"]
        - df["Discount_Amount"]
    )

    df.loc[
        df["Transaction_Type"] == "Return",
        "Net_Revenue"
    ] *= -1

    insights = []

    # ----------------------------------
    # 1. Top-performing product
    # ----------------------------------

    product_revenue = (
        df.groupby("Product_Name")["Net_Revenue"]
        .sum()
        .sort_values(ascending=False)
    )

    top_product = product_revenue.index[0]
    top_product_revenue = float(product_revenue.iloc[0])

    insights.append({
        "type": "top_product",
        "title": "Top-performing product",
        "message": (
            f"{top_product} generated the highest net revenue "
            f"among products: PKR {top_product_revenue:,.2f}."
        ),
        "value": top_product_revenue,
    })

    # ----------------------------------
    # 2. Top-performing category
    # ----------------------------------

    category_revenue = (
        df.groupby("Category")["Net_Revenue"]
        .sum()
        .sort_values(ascending=False)
    )

    top_category = category_revenue.index[0]
    top_category_revenue = float(category_revenue.iloc[0])

    insights.append({
        "type": "top_category",
        "title": "Best-performing category",
        "message": (
            f"{top_category} is the leading category, "
            f"with net revenue of PKR {top_category_revenue:,.2f}."
        ),
        "value": top_category_revenue,
    })

    # ----------------------------------
    # 3. Top-performing region
    # ----------------------------------

    region_revenue = (
        df.groupby("Region")["Net_Revenue"]
        .sum()
        .sort_values(ascending=False)
    )

    top_region = region_revenue.index[0]
    top_region_revenue = float(region_revenue.iloc[0])

    insights.append({
        "type": "top_region",
        "title": "Best-performing region",
        "message": (
            f"{top_region} generated the highest regional "
            f"net revenue: PKR {top_region_revenue:,.2f}."
        ),
        "value": top_region_revenue,
    })

    # ----------------------------------
    # 4. Return rate
    # ----------------------------------

    total_sold_quantity = sales["Quantity"].sum()
    total_returned_quantity = returns["Quantity"].sum()

    return_rate = (
        (total_returned_quantity / total_sold_quantity) * 100
        if total_sold_quantity > 0
        else 0
    )

    insights.append({
        "type": "return_rate",
        "title": "Product return rate",
        "message": (
            f"{return_rate:.2f}% of sold units were returned."
        ),
        "value": round(float(return_rate), 2),
    })

    # ----------------------------------
    # 5. Discount rate
    # ----------------------------------

    sales_gross = (
        sales["Quantity"] * sales["Unit_Price"]
    ).sum()

    total_discount = sales["Discount_Amount"].sum()

    discount_rate = (
        (total_discount / sales_gross) * 100
        if sales_gross > 0
        else 0
    )

    insights.append({
        "type": "discount_rate",
        "title": "Sales discount rate",
        "message": (
            f"The business offered discounts equal to "
            f"{discount_rate:.2f}% of gross sales."
        ),
        "value": round(float(discount_rate), 2),
    })

    return insights
