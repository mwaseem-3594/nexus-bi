import pandas as pd
from pandas.api.types import (
    is_numeric_dtype,
    is_datetime64_any_dtype,
    is_bool_dtype,
)


def _safe_value(value):
    """Convert Pandas and NumPy values into Python values."""

    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        value = value.item()

    if isinstance(value, pd.Timestamp):
        return value.isoformat()

    return value


def profile_dataset(dataframe: pd.DataFrame) -> dict:
    """
    Generate a structural and statistical profile
    of a Pandas DataFrame.

    This function does not modify the original data.
    """

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")

    row_count = len(dataframe)
    column_count = len(dataframe.columns)

    duplicate_rows = int(dataframe.duplicated().sum())

    column_profiles = []

    for column in dataframe.columns:

        series = dataframe[column]

        missing_count = int(series.isna().sum())

        if row_count > 0:
            missing_percentage = round(
                (missing_count / row_count) * 100, 2
            )
        else:
            missing_percentage = 0.0

        unique_count = int(series.nunique(dropna=True))

        column_info = {
            "column_name": str(column),
            "data_type": str(series.dtype),
            "missing_count": missing_count,
            "missing_percentage": missing_percentage,
            "unique_count": unique_count,
        }

        # Numeric statistics
        if (
            is_numeric_dtype(series)
            and not is_bool_dtype(series)
        ):

            column_info["statistics"] = {
                "min": _safe_value(series.min()),
                "max": _safe_value(series.max()),
                "mean": _safe_value(series.mean()),
                "median": _safe_value(series.median()),
                "std": _safe_value(series.std()),
            }

        # Datetime statistics
        elif is_datetime64_any_dtype(series):

            column_info["statistics"] = {
                "minimum_date": _safe_value(series.min()),
                "maximum_date": _safe_value(series.max()),
            }

        # Boolean statistics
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

        # Text and categorical statistics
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

    report = {
        "row_count": row_count,
        "column_count": column_count,
        "duplicate_row_count": duplicate_rows,
        "columns": column_profiles,
    }

    return report
