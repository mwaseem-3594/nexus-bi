from pathlib import Path

import pandas as pd

from backend.app.services.ingestion.loader import load_dataset
from backend.app.services.profiling.profiler import profile_dataset
from backend.app.services.quality.analyzer import analyze_data_quality

from backend.app.services.validation.validator import (
    REQUIRED_COLUMNS,
    validate_dataset,
)

from backend.app.services.metrics.calculator import (
    calculate_sales_metrics,
    calculate_product_profitability,
    calculate_category_profitability,
)

from backend.app.services.growth.analyzer import calculate_sales_growth
from backend.app.services.insights.analyzer import analyze_sales_insights


def _not_applicable_validation(dataframe: pd.DataFrame) -> dict:
    """Return a neutral validation result for non-retail datasets."""

    return {
        "status": "not_applicable",
        "row_count": len(dataframe),
        "error_count": 0,
        "warning_count": 0,
        "errors": [],
        "warnings": [],
    }


def _failed_result(
    message: str,
    profile: dict,
    validation: dict,
    data_quality: dict | None = None,
    metrics=None,
    product_profitability=None,
    category_profitability=None,
    sales_growth=None,
    insights=None,
) -> dict:
    """Create a consistent failed-analysis response."""

    return {
        "status": "failed",
        "message": message,
        "profile": profile,
        "data_quality": data_quality,
        "validation": validation,
        "metrics": metrics,
        "product_profitability": product_profitability,
        "category_profitability": category_profitability,
        "sales_growth": sales_growth,
        "insights": insights,
    }


def analyze_dataframe(dataframe: pd.DataFrame) -> dict:
    """
    Analyze any supported dataset.

    All datasets receive:
    1. Dataset profiling.
    2. General data-quality analysis.

    Retail-compatible datasets additionally receive:
    3. Retail transaction validation.
    4. Sales and financial metrics.
    5. Product and category profitability.
    6. Sales growth analytics.
    7. Business insights.
    """

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")

    
    # STEP 1: PROFILE THE DATASET
    profile = profile_dataset(dataframe)

    # STEP 2: IDENTIFY RETAIL DATASETS
    is_retail_dataset = REQUIRED_COLUMNS.issubset(
        set(dataframe.columns)
    )

    # STEP 3: CONFIGURE CONDITIONAL MISSING-VALUE RULES
    conditional_missing_rules = {}

    if is_retail_dataset:
        for column in ("Original_Line_ID", "Restocked"):
            if column in dataframe.columns:
                conditional_missing_rules[column] = {
                    "condition_column": "Transaction_Type",
                    "allowed_values": ["Sale"],
                }

    # STEP 4: CHECK GENERAL DATA QUALITY
    data_quality = analyze_data_quality(
        dataframe,
        profile=profile,
        conditional_missing_rules=conditional_missing_rules,
    )

    # STEP 5: SKIP RETAIL ANALYTICS FOR NON-RETAIL DATASETS
    if not is_retail_dataset:
      return {
        "status": "success",
        "message": "Dataset profiling and data quality analysis completed.",
        "profile": profile,
        "data_quality": data_quality,
        "validation": _not_applicable_validation(dataframe),
        "metrics": None,
        "product_profitability": None,
        "category_profitability": None,
        "sales_growth": None,
        "insights": None,
    }

    # STEP 6: VALIDATE RETAIL TRANSACTIONS
    validation = validate_dataset(dataframe)

    if validation.get("status") != "passed":
        return _failed_result(
        message="Retail dataset validation failed. Sales analysis stopped.",
        profile=profile,
        validation=validation,
        data_quality=data_quality,
     )
    # STEP 7: CALCULATE FINANCIAL METRICS
    try:
        metrics = calculate_sales_metrics(dataframe)

    except (ValueError, TypeError) as error:
        return _failed_result(
            message=f"Financial metrics calculation failed: {error}",
            profile=profile,
            validation=validation,
            data_quality=data_quality,
        )

    # STEP 8: CALCULATE PRODUCT PROFITABILITY
    try:
        product_profitability = calculate_product_profitability(
            dataframe
        )

    except (ValueError, TypeError) as error:
        return _failed_result(
            message=f"Product profitability calculation failed: {error}",
            profile=profile,
            validation=validation,
            data_quality=data_quality,
            metrics=metrics,
        )

    # STEP 9: CALCULATE CATEGORY PROFITABILITY
    try:
        category_profitability = calculate_category_profitability(
            dataframe
        )

    except (ValueError, TypeError) as error:
        return _failed_result(
            message=f"Category profitability calculation failed: {error}",
            profile=profile,
            validation=validation,
            data_quality=data_quality,
            metrics=metrics,
            product_profitability=product_profitability,
        )

    # STEP 10: CALCULATE SALES GROWTH
    try:
        sales_growth = calculate_sales_growth(dataframe)

    except (ValueError, TypeError) as error:
        return _failed_result(
            message=f"Sales growth calculation failed: {error}",
            profile=profile,
            validation=validation,
            data_quality=data_quality,
            metrics=metrics,
            product_profitability=product_profitability,
            category_profitability=category_profitability,
        )

    # STEP 11: GENERATE BUSINESS INSIGHTS
    try:
        insights = analyze_sales_insights(
            dataframe,
            product_profitability=product_profitability,
            category_profitability=category_profitability,
        )

    except (ValueError, TypeError) as error:
        return _failed_result(
            message=f"Business insights generation failed: {error}",
            profile=profile,
            validation=validation,
            data_quality=data_quality,
            metrics=metrics,
            product_profitability=product_profitability,
            category_profitability=category_profitability,
            sales_growth=sales_growth,
        )

    # STEP 12: RETURN COMPLETE RETAIL ANALYSIS
    return {
        "status": "success",
        "message": "Nexus BI retail analysis completed successfully.",
        "profile": profile,
        "data_quality": data_quality,
        "validation": validation,
        "metrics": metrics,
        "product_profitability": product_profitability,
        "category_profitability": category_profitability,
        "sales_growth": sales_growth,
        "insights": insights,
    }


def analyze_file(file_path: str | Path, sheet_name=0) -> dict:
    """
    Load a CSV or Excel file and analyze its contents.
    """

    file_path = Path(file_path)

    dataframe = load_dataset(
        file_path,
        sheet_name=sheet_name,
    )

    result = analyze_dataframe(dataframe)
    result["file_name"] = file_path.name

    return result