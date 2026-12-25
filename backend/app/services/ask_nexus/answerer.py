import math

from backend.app.schemas.analysis import DatasetAnalysisResponse


def _money(value, currency):
    """Format a finite saved numeric value as money."""
    if value is None:
        return None

    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None

    if not math.isfinite(number):
        return None

    return f"{currency} {number:,.2f}"


def _percentage(value):
    if value is None:
        return None

    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None

    if not math.isfinite(number):
        return None

    return f"{number:,.2f}%"


def _unavailable(question, message):
    return {
        "question": question,
        "answered": False,
        "answer": message,
        "evidence": [],
    }


def _find_insight(analysis, insight_type):
    for insight in analysis.insights or []:
        if insight.type == insight_type:
            return insight
    return None


def _contains(text, terms):
    return any(term in text for term in terms)


def answer_question(question: str, result: dict) -> dict:
    """
    Answer supported questions using saved Nexus BI analysis evidence.

    This service does not execute user-supplied SQL or Python, make
    external API calls, or independently calculate financial metrics.
    """

    normalized = " ".join(question.lower().strip().split())
    analysis = DatasetAnalysisResponse.model_validate(result)

    if analysis.status != "success":
        return _unavailable(
            question,
            "This analysis was not completed successfully.",
        )

    metrics = analysis.metrics
    currency = metrics.currency if metrics else "PKR"

    # --------------------------------------------------
    # DATA QUALITY
    # --------------------------------------------------

    if _contains(normalized, (
        "data quality",
        "quality status",
        "missing values",
        "missing data",
        "duplicate rows",
    )):
        quality = analysis.data_quality

        if quality is None:
            return _unavailable(
                question,
                "Data quality information is unavailable in this analysis.",
            )

        return {
            "question": question,
            "answered": True,
            "answer": (
                f"Data quality status: {quality.status}. "
                f"Rows: {quality.row_count:,}. "
                f"Columns: {quality.column_count:,}. "
                f"Missing values: {quality.missing_value_count:,}. "
                f"Duplicate rows: {quality.duplicate_row_count:,}."
            ),
            "evidence": ["data_quality"],
        }

    # --------------------------------------------------
    # DATASET PROFILE
    # --------------------------------------------------

    if _contains(normalized, (
        "how many rows",
        "number of rows",
        "row count",
        "how many columns",
        "number of columns",
        "column count",
        "dataset size",
    )):
        profile = analysis.profile

        if profile is None:
            return _unavailable(
                question,
                "Dataset profile information is unavailable.",
            )

        return {
            "question": question,
            "answered": True,
            "answer": (
                f"The dataset contains {profile.row_count:,} rows "
                f"and {profile.column_count:,} columns."
            ),
            "evidence": ["profile.row_count", "profile.column_count"],
        }

    # --------------------------------------------------
    # BUSINESS INSIGHTS
    # --------------------------------------------------

    if _contains(normalized, (
        "business issues",
        "biggest problems",
        "key issues",
        "recommendations",
        "what should i focus",
        "what should we focus",
        "business insights",
        "key insights",
    )):
        insights = analysis.insights or []

        if not insights:
            return _unavailable(
                question,
                "No business insights are available in this analysis.",
            )

        lines = []

        for insight in insights:
            line = f"{insight.title}: {insight.message}"

            if insight.recommendation:
                line += f" Recommendation: {insight.recommendation}"

            lines.append(line)

        return {
            "question": question,
            "answered": True,
            "answer": (
                "Here are the available business insights:\n"
                + "\n".join(lines)
            ),
            "evidence": ["insights"],
        }

    # --------------------------------------------------
    # LOSS-MAKING PRODUCTS
    # --------------------------------------------------

    if _contains(normalized, (
        "loss-making product",
        "loss making product",
        "products making a loss",
        "products with losses",
    )):
        insight = _find_insight(analysis, "loss_making_products")

        if insight is None:
            return _unavailable(
                question,
                "Loss-making product information is unavailable "
                "in this saved analysis.",
            )

        return {
            "question": question,
            "answered": True,
            "answer": insight.message,
            "evidence": ["insights.loss_making_products"],
        }

    # SALES GROWTH AND MONTHLY TRENDS
    # --------------------------------------------------

    trend_question = _contains(normalized, (
        "sales trend",
        "revenue trend",
        "sales change over time",
        "revenue change over time",
        "sales over time",
        "revenue over time",
        "month over month",
        "monthly growth",
        "monthly revenue",
        "sales growth",
        "revenue growth",
    ))

    if trend_question:
        growth = analysis.sales_growth

        if growth is None or not growth.monthly_revenue:
            return _unavailable(
                question,
                "Monthly sales growth information is unavailable.",
            )

        lines = []

        for point in growth.monthly_revenue:
            month_label = point.month.strftime("%B %Y")
            revenue = _money(point.net_revenue, growth.currency)

            if revenue is None:
                continue

            line = f"{month_label}: {revenue}"

            if point.revenue_change is not None:
                change = _money(point.revenue_change, growth.currency)
                if change is not None:
                    line += f"; change: {change}"

            if point.growth_percentage is not None:
                percentage = _percentage(point.growth_percentage)
                if percentage is not None:
                    line += f"; growth: {percentage}"

            lines.append(line)

        if not lines:
            return _unavailable(
                question,
                "Monthly revenue values are unavailable.",
            )

        return {
            "question": question,
            "answered": True,
            "answer": (
                "Saved monthly sales performance:\n"
                + "\n".join(lines)
            ),
            "evidence": [
                "sales_growth.monthly_revenue.month",
                "sales_growth.monthly_revenue.net_revenue",
                "sales_growth.monthly_revenue.revenue_change",
                "sales_growth.monthly_revenue.growth_percentage",
            ],
        }

    # --------------------------------------------------
    # BEST PERFORMING MONTH
    # --------------------------------------------------

    if _contains(normalized, (
        "best month",
        "best performing month",
        "highest revenue month",
        "month had the highest revenue",
    )):
        growth = analysis.sales_growth

        if growth is None or growth.best_performing_month is None:
            return _unavailable(
                question,
                "Best performing month information is unavailable.",
            )

        best = growth.best_performing_month
        value = _money(best.net_revenue, growth.currency)

        if value is None:
            return _unavailable(
                question,
                "Best performing month revenue is unavailable.",
            )

        return {
            "question": question,
            "answered": True,
            "answer": (
                f"The best performing month was "
                f"{best.month.strftime('%B %Y')}, "
                f"with net revenue of {value}."
            ),
            "evidence": [
                "sales_growth.best_performing_month",
            ],
        }

    # --------------------------------------------------
    # CLARIFY AMBIGUOUS FINANCIAL QUESTIONS
    # --------------------------------------------------

    if _contains(normalized, (
        "how much did we make",
        "how much did i make",
        "how much money did",
        "how much did the business make",
        "how much did my business make",
    )):
        return _unavailable(
            question,
            "Do you mean net revenue or gross profit? "
            "Please specify which financial measure you want.",
        )

    # --------------------------------------------------
    # RETAIL FINANCIAL METRICS
    # --------------------------------------------------

    if metrics is None:
        return _unavailable(
            question,
            "Retail financial metrics are not available for this dataset. "
            "I can answer questions using its available profile and "
            "data quality information.",
        )

    # Net revenue aggregate. Entity-ranking questions are handled below.
    if (
        not any(
            entity in normalized
            for entity in ("product", "categor", "region")
        )
        and _contains(normalized, (
            "net revenue",
            "total revenue",
            "total sales revenue",
            "sales revenue",
        ))
    ):
        value = _money(metrics.net_revenue, currency)

        if value is None:
            return _unavailable(question, "Net revenue is unavailable.")

        return {
            "question": question,
            "answered": True,
            "answer": f"Net revenue was {value}.",
            "evidence": ["metrics.net_revenue", "metrics.currency"],
        }

    # Gross profit
    if (
        "product" not in normalized
        and "categor" not in normalized
        and "margin" not in normalized
        and _contains(normalized, (
            "gross profit",
            "profit earned",
            "total profit",
        ))
    ):
        value = _money(metrics.gross_profit, currency)

        if value is None:
            return _unavailable(question, "Gross profit is unavailable.")

        return {
            "question": question,
            "answered": True,
            "answer": f"Gross profit was {value}.",
            "evidence": ["metrics.gross_profit", "metrics.currency"],
        }

    # Average order value
    if _contains(normalized, (
        "average order value",
        "average value per order",
        "aov",
    )):
        value = _money(metrics.average_order_value, currency)

        if value is None:
            return _unavailable(
                question,
                "Average order value is unavailable.",
            )

        return {
            "question": question,
            "answered": True,
            "answer": f"Average order value was {value}.",
            "evidence": [
                "metrics.average_order_value",
                "metrics.currency",
            ],
        }

    # Profit margin
    if _contains(normalized, (
        "gross profit margin",
        "gross margin",
        "profit margin",
        "margin percentage",
    )):
        value = _percentage(metrics.profit_margin_percentage)

        if value is None:
            return _unavailable(question, "Profit margin is unavailable.")

        return {
            "question": question,
            "answered": True,
            "answer": f"Profit margin was {value}.",
            "evidence": ["metrics.profit_margin_percentage"],
        }

    # Return rate
    if _contains(normalized, (
        "return rate",
        "returns percentage",
    )):
        value = _percentage(metrics.return_rate_percentage)

        if value is None:
            return _unavailable(question, "Return rate is unavailable.")

        return {
            "question": question,
            "answered": True,
            "answer": f"Return rate was {value}.",
            "evidence": ["metrics.return_rate_percentage"],
        }

    # Discount rate
    if _contains(normalized, (
        "discount rate",
        "discount percentage",
    )):
        value = _percentage(metrics.discount_rate_percentage)

        if value is None:
            return _unavailable(question, "Discount rate is unavailable.")

        return {
            "question": question,
            "answered": True,
            "answer": f"Discount rate was {value}.",
            "evidence": ["metrics.discount_rate_percentage"],
        }

    # Total orders
    if "order" in normalized and _contains(normalized, (
        "how many",
        "number of",
        "order count",
        "count of orders",
        "orders count",
        "total orders",
    )):
        return {
            "question": question,
            "answered": True,
            "answer": f"Total orders: {metrics.total_orders:,}.",
            "evidence": ["metrics.total_orders"],
        }

    # --------------------------------------------------
    # PRODUCT PROFITABILITY
    # --------------------------------------------------

    product_profit_question = (
        "product" in normalized
        and _contains(normalized, (
            "most profitable",
            "highest profit",
            "highest gross profit",
            "contributed the most to our profitability",
            "contributed most to our profitability",
            "contributed the most to profitability",
            "contributed most to profitability",
            "least profitable",
            "lowest profit",
        ))
    )

    if product_profit_question:
        products = analysis.product_profitability or []

        if not products:
            return _unavailable(
                question,
                "Product profitability details are unavailable "
                "in this saved analysis.",
            )

        least = _contains(normalized, (
            "least profitable",
            "lowest profit",
        ))

        selected = (
            min(products, key=lambda item: item.gross_profit)
            if least
            else max(products, key=lambda item: item.gross_profit)
        )

        label = (
            "Least profitable product"
            if least
            else "Most profitable product"
        )
        value = _money(selected.gross_profit, selected.currency)

        if value is None:
            return _unavailable(
                question,
                "The product profit value is unavailable.",
            )

        return {
            "question": question,
            "answered": True,
            "answer": (
                f"{label}: {selected.product_name}, "
                f"with gross profit of {value}."
            ),
            "evidence": [
                f"product_profitability[{selected.product_id}].product_name",
                f"product_profitability[{selected.product_id}].gross_profit",
            ],
        }

    # --------------------------------------------------
    # CATEGORY PROFITABILITY
    # --------------------------------------------------

    category_profit_question = (
        "categor" in normalized
        and _contains(normalized, (
            "most profitable",
            "highest profit",
            "highest gross profit",
            "most profit",
            "least profitable",
            "lowest profit",
        ))
    )

    if category_profit_question:
        categories = analysis.category_profitability or []

        if not categories:
            return _unavailable(
                question,
                "Category profitability details are unavailable "
                "in this saved analysis.",
            )

        least = _contains(normalized, (
            "least profitable",
            "lowest profit",
        ))

        selected = (
            min(categories, key=lambda item: item.gross_profit)
            if least
            else max(categories, key=lambda item: item.gross_profit)
        )

        label = (
            "Least profitable category"
            if least
            else "Most profitable category"
        )
        value = _money(selected.gross_profit, selected.currency)

        if value is None:
            return _unavailable(
                question,
                "The category profit value is unavailable.",
            )

        return {
            "question": question,
            "answered": True,
            "answer": (
                f"{label}: {selected.category}, "
                f"with gross profit of {value}."
            ),
            "evidence": [
                f"category_profitability[{selected.category}].category",
                f"category_profitability[{selected.category}].gross_profit",
            ],
        }

    # --------------------------------------------------
    # REVENUE RANKINGS
    # --------------------------------------------------

    product_by_revenue = (
        "product" in normalized
        and _contains(normalized, (
            "top product",
            "best selling product",
            "highest revenue product",
            "highest net revenue",
            "most revenue",
            "which product performed best",
            "which product did best",
            "best performing product",
        ))
    )

    if product_by_revenue:
        insight = _find_insight(analysis, "top_product")

        if insight is None:
            return _unavailable(
                question,
                "Top product by net revenue is unavailable "
                "in this analysis.",
            )

        return {
            "question": question,
            "answered": True,
            "answer": (
                f"Top product by net revenue: {insight.message}"
            ),
            "evidence": ["insights.top_product"],
        }

    category_by_revenue = (
        "categor" in normalized
        and _contains(normalized, (
            "top category",
            "best category",
            "highest revenue category",
            "highest net revenue",
        ))
    )

    if category_by_revenue:
        insight = _find_insight(analysis, "top_category")

        if insight is None:
            return _unavailable(
                question,
                "Top category by net revenue is unavailable "
                "in this analysis.",
            )

        return {
            "question": question,
            "answered": True,
            "answer": (
                f"Top category by net revenue: {insight.message}"
            ),
            "evidence": ["insights.top_category"],
        }

    # Region by net revenue
    region_by_revenue = (
        "region" in normalized
        and _contains(normalized, (
            "top region",
            "highest revenue region",
            "highest net revenue",
            "most revenue",
        ))
    )

    if region_by_revenue:
        insight = _find_insight(analysis, "top_region")

        if insight is None:
            return _unavailable(
                question,
                "Top region by net revenue is unavailable "
                "in this analysis.",
            )

        return {
            "question": question,
            "answered": True,
            "answer": (
                f"Top region by net revenue: {insight.message}"
            ),
            "evidence": ["insights.top_region"],
        }

    return _unavailable(
        question,
        "I cannot answer that question yet. "
        "Try asking about net revenue, gross profit, orders, "
        "average order value, profit margin, return rate, "
        "discount rate, product or category profitability, "
        "monthly sales trends, best performing month, "
        "dataset size, data quality, or business insights.",
    )
