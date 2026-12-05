
import math

import numpy as np
import pandas as pd
from pandas.api.types import (
    is_numeric_dtype,
    is_datetime64_any_dtype,
    is_bool_dtype,
)


def _safe_value(value):
    """
    Convert Pandas and NumPy values into JSON-safe Python values.

    Missing and non-finite values become None.
    Pandas timestamps become ISO-formatted strings.
    """

    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        value = value.item()

    if isinstance(value, pd.Timestamp):
        return value.isoformat()

    if isinstance(value, float) and not math.isfinite(value):
        return None

    return value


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
    - Datetime statistics
    - Boolean value counts
    - Top categorical values

    This function does not modify the original DataFrame.
    """

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")

    row_count = len(dataframe)
    column_count = len(dataframe.columns)

    duplicate_rows = int(dataframe.duplicated().sum())

    column_profiles = []

    for column in dataframe.columns:

        series = dataframe[column]

        # Count missing values.
        missing_count = int(series.isna().sum())

        # Calculate missing percentage.
        if row_count > 0:
            missing_percentage = round(
                (missing_count / row_count) * 100,
                2,
            )
        else:
            missing_percentage = 0.0

        # Count unique non-missing values.
        unique_count = int(series.nunique(dropna=True))

        # Basic column information.
        column_info = {
            "column_name": str(column),
            "data_type": str(series.dtype),
            "missing_count": missing_count,
            "missing_percentage": missing_percentage,
            "unique_count": unique_count,
        }

        # 1. Numeric statistics.
        if (
            is_numeric_dtype(series)
            and not is_bool_dtype(series)
        ):

            # Exclude positive and negative infinity.
            finite_series = series.replace(
                [np.inf, -np.inf],
                np.nan,
            )

            column_info["statistics"] = {
                "min": _safe_value(finite_series.min()),
                "max": _safe_value(finite_series.max()),
                "mean": _safe_value(finite_series.mean()),
                "median": _safe_value(finite_series.median()),
                "std": _safe_value(finite_series.std()),
            }

        # 2. Datetime statistics.
        elif is_datetime64_any_dtype(series):

            column_info["statistics"] = {
                "minimum_date": _safe_value(series.min()),
                "maximum_date": _safe_value(series.max()),
            }

        # 3. Boolean statistics.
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

        # 4. Text and categorical statistics.
        else:

            column_info["top_values"] = [
                {
                    "value": str(value),
                    "count": int(count),
                }
                for value, count in series.value_counts(
                    dropna=True
                ).head(5).items()
            ]

        column_profiles.append(column_info)

    # Final profiling report.
    report = {
        "row_count": row_count,
        "column_count": column_count,
        "duplicate_row_count": duplicate_rows,
        "columns": column_profiles,
    }

    return report
