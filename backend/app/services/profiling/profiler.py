
import math
import re

import numpy as np
import pandas as pd

from pandas.api.types import (
    is_numeric_dtype,
    is_datetime64_any_dtype,
    is_bool_dtype,
)


# ============================================================
# 1. BUSINESS COLUMN DETECTION
# ============================================================

BUSINESS_COLUMN_ALIASES = {
    "date": {
        "date",
        "orderdate",
        "transactiondate",
        "salesdate",
        "invoicedate",
        "purchasedate",
        "deliverydate",
    },
    "revenue": {
        "sales",
        "revenue",
        "totalsales",
        "totalrevenue",
        "netsales",
        "grosssales",
        "salesamount",
        "revenueamount",
        "totalamount",
    },
    "profit": {
        "profit",
        "netprofit",
        "grossprofit",
        "totalprofit",
    },
    "cost": {
        "cost",
        "costprice",
        "unitcost",
        "cogs",
        "costofgoods",
        "costofgoodssold",
        "totalcost",
    },
    "quantity": {
        "quantity",
        "qty",
        "units",
        "unitssold",
        "quantitysold",
        "quantityordered",
    },
    "product": {
        "product",
        "productname",
        "productid",
        "item",
        "itemname",
        "itemid",
        "sku",
    },
    "category": {
        "category",
        "productcategory",
        "itemcategory",
    },
    "customer": {
        "customer",
        "customerid",
        "customername",
        "client",
        "clientid",
        "clientname",
    },
    "region": {
        "region",
        "city",
        "country",
        "state",
        "province",
        "location",
        "salesregion",
    },
}


def _normalize_column_name(column_name: str) -> str:
    """Normalize column names before matching business aliases."""

    return re.sub(
        r"[^a-z0-9]",
        "",
        str(column_name).strip().lower(),
    )


# ============================================================
# 2. CATEGORICAL ANALYSIS SETTINGS
# ============================================================

TOP_CATEGORIES_LIMIT = 5

RARE_CATEGORY_PERCENTAGE = 1.0

RARE_CATEGORIES_LIMIT = 10

HIGH_CARDINALITY_MIN_UNIQUE = 50

HIGH_CARDINALITY_MIN_RATIO = 0.50


# ============================================================
# 3. CATEGORICAL COLUMN ANALYSIS
# ============================================================

def analyze_categorical_column(series: pd.Series) -> dict:
    """
    Analyze the distribution of values in a categorical column.

    Calculates:
    - Unique category count
    - Cardinality ratio
    - High-cardinality indicator
    - Rare category count
    - Most frequent categories
    - Rare categories

    Missing values are excluded.
    """

    non_missing = series.dropna()

    total_values = len(non_missing)

    if total_values == 0:
        return {
            "unique_category_count": 0,
            "cardinality_ratio": 0.0,
            "is_high_cardinality": False,
            "rare_category_count": 0,
            "most_frequent_categories": [],
            "rare_categories": [],
        }

    value_counts = non_missing.value_counts(dropna=True)

    unique_count = int(len(value_counts))

    cardinality_ratio = unique_count / total_values

    def build_category_item(value, count):
        percentage = (
            int(count) / total_values
        ) * 100

        return {
            "value": str(value),
            "count": int(count),
            "percentage": round(percentage, 2),
        }

    # Most frequent categories.
    most_frequent_categories = [
        build_category_item(value, count)
        for value, count in value_counts.head(
            TOP_CATEGORIES_LIMIT
        ).items()
    ]

    # Categories appearing in less than 1% of records.
    rare_values = value_counts[
        (value_counts / total_values * 100)
        < RARE_CATEGORY_PERCENTAGE
    ]

    # Show least frequent categories first.
    rare_values = rare_values.sort_values(
        ascending=True,
        kind="stable",
    )

    rare_categories = [
        build_category_item(value, count)
        for value, count in rare_values.head(
            RARE_CATEGORIES_LIMIT
        ).items()
    ]

    is_high_cardinality = (
        unique_count >= HIGH_CARDINALITY_MIN_UNIQUE
        and cardinality_ratio >= HIGH_CARDINALITY_MIN_RATIO
    )

    return {
        "unique_category_count": unique_count,
        "cardinality_ratio": round(cardinality_ratio, 4),
        "is_high_cardinality": is_high_cardinality,
        "rare_category_count": int(len(rare_values)),
        "most_frequent_categories": most_frequent_categories,
        "rare_categories": rare_categories,
    }


# ============================================================
# 4. AUTOMATIC DATE DETECTION
# ============================================================

def detect_date_values(series: pd.Series) -> pd.Series | None:
    """
    Detect date values stored as text.

    Requires at least 90% of sampled non-missing values
    to be valid dates.
    """

    if is_datetime64_any_dtype(series):
        return series

    # Only inspect object and string columns.
    if not (
        pd.api.types.is_object_dtype(series)
        or pd.api.types.is_string_dtype(series)
    ):
        return None

    non_missing = series.dropna()

    if non_missing.empty:
        return None

    # Inspect up to 1,000 values.
    sample = non_missing.head(1000)

    # Avoid treating numeric-looking text as dates.
    numeric_pattern = r"^\s*[+-]?\d+(\.\d+)?\s*$"

    if sample.astype(str).str.match(numeric_pattern).all():
        return None

    parsed_sample = pd.to_datetime(
        sample,
        errors="coerce",
        format="mixed",
        dayfirst=False,
    )

    success_rate = parsed_sample.notna().mean()

    if success_rate < 0.90:
        return None

    # Parse the complete column.
    return pd.to_datetime(
        series,
        errors="coerce",
        format="mixed",
        dayfirst=False,
    )


# ============================================================
# 5. BUSINESS ROLE DETECTION
# ============================================================

def detect_business_role(
    series: pd.Series,
    column_name: str,
    parsed_dates: pd.Series | None = None,
) -> str | None:
    """
    Identify the likely business meaning of a column.

    Checks known column names first, then actual date values.
    """

    normalized_name = _normalize_column_name(column_name)

    for business_role, aliases in BUSINESS_COLUMN_ALIASES.items():

        normalized_aliases = {
            _normalize_column_name(alias)
            for alias in aliases
        }

        if normalized_name in normalized_aliases:
            return business_role

    if parsed_dates is None:
        parsed_dates = detect_date_values(series)

    if parsed_dates is not None:
        return "date"

    return None


# ============================================================
# 6. SAFE VALUE CONVERSION
# ============================================================

def _safe_value(value):
    """
    Convert Pandas and NumPy values into JSON-safe values.

    Missing and non-finite values become None.
    Timestamps become ISO-formatted strings.
    """

    if pd.isna(value):
        return None

    if isinstance(value, (pd.Timestamp, np.datetime64)):
        return pd.Timestamp(value).isoformat()

    if hasattr(value, "item"):
        value = value.item()

    if isinstance(value, (float, np.floating)):
        if not math.isfinite(value):
            return None

    return value


# ============================================================
# 7. NUMERIC COLUMN ANALYSIS
# ============================================================

def analyze_numeric_column(series: pd.Series) -> dict:
    """
    Analyze a numeric column.

    Calculates:
    - Minimum and maximum
    - Mean, median and standard deviation
    - Q1, Q2 and Q3
    - Interquartile range (IQR)
    - Lower and upper outlier boundaries
    - Outlier count and percentage
    - Skewness

    Uses the 1.5 x IQR method for outlier detection.

    Missing and infinite values are excluded.
    """

    # Remove missing and infinite values.
    finite_series = series.replace(
        [np.inf, -np.inf],
        np.nan,
    ).dropna()

    total_values = len(finite_series)

    # Handle columns with no valid numeric values.
    if total_values == 0:
        return {
            "min": None,
            "max": None,
            "mean": None,
            "median": None,
            "std": None,
            "q1": None,
            "q2": None,
            "q3": None,
            "iqr": None,
            "lower_bound": None,
            "upper_bound": None,
            "outlier_count": 0,
            "outlier_percentage": 0.0,
            "skewness": None,
        }

    # Calculate quartiles.
    q1 = finite_series.quantile(0.25)
    q2 = finite_series.quantile(0.50)
    q3 = finite_series.quantile(0.75)

    # Calculate interquartile range.
    iqr = q3 - q1

    # Calculate outlier boundaries.
    lower_bound = q1 - (1.5 * iqr)
    upper_bound = q3 + (1.5 * iqr)

    # Identify values outside the boundaries.
    outliers = (
        (finite_series < lower_bound)
        | (finite_series > upper_bound)
    )

    outlier_count = int(outliers.sum())

    outlier_percentage = (
        outlier_count / total_values
    ) * 100

    # Calculate skewness when enough values exist.
    skewness = (
        finite_series.skew()
        if total_values >= 3
        else None
    )

    return {
        # Basic statistics.
        "min": _safe_value(finite_series.min()),
        "max": _safe_value(finite_series.max()),
        "mean": _safe_value(finite_series.mean()),
        "median": _safe_value(finite_series.median()),
        "std": _safe_value(finite_series.std()),

        # Quartiles.
        "q1": _safe_value(q1),
        "q2": _safe_value(q2),
        "q3": _safe_value(q3),

        # Interquartile range.
        "iqr": _safe_value(iqr),

        # Outlier boundaries.
        "lower_bound": _safe_value(lower_bound),
        "upper_bound": _safe_value(upper_bound),

        # Outlier information.
        "outlier_count": outlier_count,
        "outlier_percentage": round(
            outlier_percentage,
            2,
        ),

        # Distribution shape.
        "skewness": _safe_value(skewness),
    }


# ============================================================
# 8. MAIN DATASET PROFILER
# ============================================================

def profile_dataset(dataframe: pd.DataFrame) -> dict:
    """
    Generate a structural and statistical profile
    of a Pandas DataFrame.

    Includes:
    - Row count
    - Column count
    - Duplicate row count
    - Missing values
    - Unique values
    - Numeric statistics
    - Quartiles and outlier detection
    - Skewness
    - Datetime statistics
    - Boolean value counts
    - Top categorical values
    - Detailed categorical analysis
    - Automatic business-column detection

    This function does not modify the original DataFrame.
    """

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError(
            "Input must be a Pandas DataFrame."
        )

    row_count = len(dataframe)

    column_count = len(dataframe.columns)

    duplicate_rows = int(
        dataframe.duplicated().sum()
    )

    column_profiles = []

    # Analyze every column.
    for column in dataframe.columns:

        series = dataframe[column]

        # ----------------------------------------------------
        # Basic column information
        # ----------------------------------------------------

        missing_count = int(
            series.isna().sum()
        )

        if row_count > 0:
            missing_percentage = round(
                (missing_count / row_count) * 100,
                2,
            )
        else:
            missing_percentage = 0.0

        unique_count = int(
            series.nunique(dropna=True)
        )

        # Detect dates once and reuse the result.
        parsed_dates = detect_date_values(series)

        column_info = {
            "column_name": str(column),
            "data_type": str(series.dtype),
            "business_role": detect_business_role(
                series,
                str(column),
                parsed_dates,
            ),
            "missing_count": missing_count,
            "missing_percentage": missing_percentage,
            "unique_count": unique_count,
        }

        # ----------------------------------------------------
        # 1. Numeric statistics and outlier analysis
        # ----------------------------------------------------

        if (
            is_numeric_dtype(series)
            and not is_bool_dtype(series)
        ):

            column_info["statistics"] = (
                analyze_numeric_column(series)
            )

        # ----------------------------------------------------
        # 2. Datetime statistics
        # ----------------------------------------------------

        elif parsed_dates is not None:

            column_info["statistics"] = {
                "minimum_date": _safe_value(
                    parsed_dates.min()
                ),
                "maximum_date": _safe_value(
                    parsed_dates.max()
                ),
            }

        # ----------------------------------------------------
        # 3. Boolean statistics
        # ----------------------------------------------------

        elif is_bool_dtype(series):

            column_info["value_counts"] = [
                {
                    "value": str(value),
                    "count": int(count),
                }
                for value, count in series.value_counts(
                    dropna=True
                ).head(5).items()
            ]

        # ----------------------------------------------------
        # 4. Text and categorical statistics
        # ----------------------------------------------------

        else:

            # Preserve the existing top_values output.
            column_info["top_values"] = [
                {
                    "value": str(value),
                    "count": int(count),
                }
                for value, count in series.value_counts(
                    dropna=True
                ).head(5).items()
            ]

            # Detailed categorical analysis.
            column_info["categorical_analysis"] = (
                analyze_categorical_column(series)
            )

        column_profiles.append(column_info)

    # --------------------------------------------------------
    # Final dataset report
    # --------------------------------------------------------

    return {
        "row_count": row_count,
        "column_count": column_count,
        "duplicate_row_count": duplicate_rows,
        "columns": column_profiles,
    }
