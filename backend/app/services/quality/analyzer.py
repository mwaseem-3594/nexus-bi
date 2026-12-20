
"""General-purpose data-quality analysis for Nexus BI."""

from __future__ import annotations

import numpy as np
import pandas as pd
from pandas.api.types import is_numeric_dtype


def analyze_data_quality(
    dataframe: pd.DataFrame,
    profile: dict | None = None,
    conditional_missing_rules: dict | None = None,
) -> dict:
    """Analyze data-quality problems without modifying the DataFrame."""

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")

    # Use an empty dictionary when no conditional rules are provided.
    if conditional_missing_rules is None:
        conditional_missing_rules = {}

    if not isinstance(conditional_missing_rules, dict):
        raise TypeError("Conditional missing rules must be a dictionary.")

    # Validate conditional missing-value rules.
    for column, rule in conditional_missing_rules.items():
        if column not in dataframe.columns:
            raise ValueError(
                f"Conditional missing rule references unknown column: {column}"
            )

        if not isinstance(rule, dict):
            raise ValueError(
                f"Invalid conditional missing rule for column: {column}"
            )

        condition_column = rule.get("condition_column")
        allowed_values = rule.get("allowed_values")

        if condition_column not in dataframe.columns:
            raise ValueError(
                f"Unknown condition column: {condition_column}"
            )

        if not isinstance(allowed_values, (list, tuple, set)):
            raise ValueError(
                f"allowed_values must be a list, tuple, or set for {column}"
            )

    issues: list[dict] = []
    missing_value_count = 0

    def get_row_numbers(mask: pd.Series) -> list[int]:
        values = mask.fillna(False).to_numpy(dtype=bool)

        return [
            position + 2
            for position, matched in enumerate(values)
            if matched
        ]

    def add_issue(
        severity: str,
        code: str,
        message: str,
        count: int,
        column_name: str | None = None,
        row_numbers: list[int] | None = None,
    ) -> None:
        issues.append({
            "severity": severity,
            "code": code,
            "message": message,
            "count": count,
            "column_name": column_name,
            "row_numbers": row_numbers or [],
        })

    # 1. Missing values and empty columns.
    for column in dataframe.columns:
        series = dataframe[column]

        blank_mask = (
            series.astype("string").str.strip().eq("").fillna(False)
        )

        missing_mask = series.isna() | blank_mask

        # Ignore missing values where the field is not applicable.
        rule = conditional_missing_rules.get(column)

        if rule is not None:
            condition_column = rule["condition_column"]
            allowed_values = rule["allowed_values"]

            expected_missing_mask = dataframe[
                condition_column
            ].isin(allowed_values)

            missing_mask = missing_mask & ~expected_missing_mask

        missing_rows = get_row_numbers(missing_mask)
        missing_count = int(missing_mask.sum())

        missing_value_count += missing_count

        if missing_count:
            add_issue(
                "warning",
                "MISSING_VALUES",
                f"Column '{column}' contains missing or blank values.",
                missing_count,
                str(column),
                missing_rows,
            )

        if len(dataframe) > 0 and missing_count == len(dataframe):
            add_issue(
                "error",
                "EMPTY_COLUMN",
                f"Column '{column}' contains no usable values.",
                missing_count,
                str(column),
                missing_rows,
            )

    # 2. Duplicate rows.
    duplicate_mask = dataframe.duplicated(keep=False)
    duplicate_rows = get_row_numbers(duplicate_mask)
    duplicate_row_count = len(duplicate_rows)

    if duplicate_row_count:
        add_issue(
            "warning",
            "DUPLICATE_ROWS",
            "Dataset contains duplicate rows.",
            duplicate_row_count,
            row_numbers=duplicate_rows,
        )

    # 3. Invalid values in identified date columns.
    profile_columns = (
        profile.get("columns", [])
        if isinstance(profile, dict)
        else []
    )

    date_columns = [
        item.get("column_name")
        for item in profile_columns
        if isinstance(item, dict)
        and item.get("business_role") == "date"
    ]

    for column in date_columns:
        if column not in dataframe.columns:
            continue

        series = dataframe[column]
        parsed_dates = pd.to_datetime(series, errors="coerce")

        invalid_mask = series.notna() & parsed_dates.isna()
        invalid_rows = get_row_numbers(invalid_mask)

        if invalid_rows:
            add_issue(
                "error",
                "INVALID_DATE_VALUES",
                f"Column '{column}' contains invalid date values.",
                len(invalid_rows),
                str(column),
                invalid_rows,
            )

    # 4. Infinite numeric values.
    for column in dataframe.columns:
        series = dataframe[column]

        if not is_numeric_dtype(series):
            continue

        numeric_values = pd.to_numeric(
            series,
            errors="coerce",
        ).to_numpy(dtype=float, na_value=np.nan)

        infinite_mask = pd.Series(
            np.isinf(numeric_values),
            index=dataframe.index,
        )

        infinite_rows = get_row_numbers(infinite_mask)

        if infinite_rows:
            add_issue(
                "error",
                "INFINITE_NUMERIC_VALUES",
                f"Column '{column}' contains infinite numeric values.",
                len(infinite_rows),
                str(column),
                infinite_rows,
            )

    # 5. Leading or trailing whitespace.
    for column in dataframe.columns:
        series = dataframe[column]

        if not (
            pd.api.types.is_object_dtype(series)
            or pd.api.types.is_string_dtype(series)
        ):
            continue

        whitespace_mask = series.map(
            lambda value: (
                isinstance(value, str)
                and value != value.strip()
            )
        )

        whitespace_rows = get_row_numbers(whitespace_mask)

        if whitespace_rows:
            add_issue(
                "warning",
                "INCONSISTENT_WHITESPACE",
                f"Column '{column}' contains values with leading or trailing whitespace.",
                len(whitespace_rows),
                str(column),
                whitespace_rows,
            )

    # 6. Determine overall data-quality status.
    has_errors = any(
        issue["severity"] == "error"
        for issue in issues
    )

    has_warnings = any(
        issue["severity"] == "warning"
        for issue in issues
    )

    status = (
        "failed" if has_errors
        else "warning" if has_warnings
        else "passed"
    )

    return {
        "status": status,
        "row_count": len(dataframe),
        "column_count": len(dataframe.columns),
        "missing_value_count": missing_value_count,
        "duplicate_row_count": duplicate_row_count,
        "issues": issues,
    }
