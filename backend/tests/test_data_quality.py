import pandas as pd

from backend.app.services.quality.analyzer import (
    analyze_data_quality,
)


def test_clean_dataset_passes():
    df = pd.DataFrame({
        "Product": ["Laptop", "Mouse", "Keyboard"],
        "Quantity": [2, 5, 3],
    })

    report = analyze_data_quality(df)

    assert report["status"] == "passed"
    assert report["missing_value_count"] == 0
    assert report["duplicate_row_count"] == 0
    assert report["issues"] == []


def test_missing_values_are_detected():
    df = pd.DataFrame({
        "Product": ["Laptop", None, "Mouse"],
        "Quantity": [2, 5, 3],
    })

    report = analyze_data_quality(df)

    codes = {issue["code"] for issue in report["issues"]}

    assert report["status"] == "warning"
    assert report["missing_value_count"] == 1
    assert "MISSING_VALUES" in codes


def test_blank_strings_are_detected_as_missing():
    df = pd.DataFrame({
        "Product": ["Laptop", "   ", "Mouse"],
    })

    report = analyze_data_quality(df)

    missing_issue = next(
        issue for issue in report["issues"]
        if issue["code"] == "MISSING_VALUES"
    )

    assert report["missing_value_count"] == 1
    assert missing_issue["row_numbers"] == [3]


def test_empty_column_is_detected():
    df = pd.DataFrame({
        "Product": ["Laptop", "Mouse"],
        "Notes": [None, None],
    })

    report = analyze_data_quality(df)

    codes = {issue["code"] for issue in report["issues"]}

    assert report["status"] == "failed"
    assert "EMPTY_COLUMN" in codes


def test_duplicate_rows_are_detected():
    df = pd.DataFrame({
        "Product": ["Laptop", "Mouse", "Laptop"],
        "Quantity": [2, 5, 2],
    })

    report = analyze_data_quality(df)

    duplicate_issue = next(
        issue for issue in report["issues"]
        if issue["code"] == "DUPLICATE_ROWS"
    )

    assert report["duplicate_row_count"] == 2
    assert duplicate_issue["row_numbers"] == [2, 4]
    assert report["status"] == "warning"


def test_invalid_dates_are_detected():
    df = pd.DataFrame({
        "Transaction_Date": [
            "2026-01-01",
            "not-a-date",
            "2026-01-03",
        ],
    })

    profile = {
        "columns": [{
            "column_name": "Transaction_Date",
            "business_role": "date",
        }]
    }

    report = analyze_data_quality(df, profile)

    invalid_issue = next(
        issue for issue in report["issues"]
        if issue["code"] == "INVALID_DATE_VALUES"
    )

    assert report["status"] == "failed"
    assert invalid_issue["row_numbers"] == [3]


def test_infinite_numeric_values_are_detected():
    df = pd.DataFrame({
        "Revenue": [100.0, float("inf"), 200.0],
    })

    report = analyze_data_quality(df)

    infinite_issue = next(
        issue for issue in report["issues"]
        if issue["code"] == "INFINITE_NUMERIC_VALUES"
    )

    assert report["status"] == "failed"
    assert infinite_issue["row_numbers"] == [3]


def test_inconsistent_whitespace_is_detected():
    df = pd.DataFrame({
        "Product": ["Laptop", " Mouse ", "Keyboard"],
    })

    report = analyze_data_quality(df)

    whitespace_issue = next(
        issue for issue in report["issues"]
        if issue["code"] == "INCONSISTENT_WHITESPACE"
    )

    assert report["status"] == "warning"
    assert whitespace_issue["row_numbers"] == [3]


def test_data_quality_does_not_modify_dataframe():
    df = pd.DataFrame({
        "Product": ["Laptop", " Mouse "],
        "Revenue": [100.0, float("inf")],
    })

    original = df.copy(deep=True)

    analyze_data_quality(df)

    pd.testing.assert_frame_equal(df, original)


def test_conditional_missing_values_are_ignored():
    df = pd.DataFrame({
        "Transaction_ID": ["TXN-001", "TXN-002", "TXN-003"],
        "Transaction_Type": ["Sale", "Sale", "Return"],
        "Original_Line_ID": [None, None, "LINE-001"],
        "Restocked": [None, None, "Yes"],
    })

    rules = {
        "Original_Line_ID": {
            "condition_column": "Transaction_Type",
            "allowed_values": ["Sale"],
        },
        "Restocked": {
            "condition_column": "Transaction_Type",
            "allowed_values": ["Sale"],
        },
    }

    report = analyze_data_quality(
        df,
        conditional_missing_rules=rules,
    )

    assert report["missing_value_count"] == 0
    assert report["status"] == "passed"


def test_conditional_missing_values_still_detect_required_values():
    df = pd.DataFrame({
        "Transaction_Type": ["Sale", "Return"],
        "Original_Line_ID": [None, None],
    })

    rules = {
        "Original_Line_ID": {
            "condition_column": "Transaction_Type",
            "allowed_values": ["Sale"],
        },
    }

    report = analyze_data_quality(
        df,
        conditional_missing_rules=rules,
    )

    issue = next(
        issue for issue in report["issues"]
        if issue["code"] == "MISSING_VALUES"
    )

    assert report["missing_value_count"] == 1
    assert issue["row_numbers"] == [3]
    assert report["status"] == "warning"


def test_conditional_missing_rules_do_not_modify_dataframe():
    df = pd.DataFrame({
        "Transaction_Type": ["Sale", "Return"],
        "Original_Line_ID": [None, "LINE-001"],
    })

    original = df.copy(deep=True)

    analyze_data_quality(
        df,
        conditional_missing_rules={
            "Original_Line_ID": {
                "condition_column": "Transaction_Type",
                "allowed_values": ["Sale"],
            },
        },
    )

    pd.testing.assert_frame_equal(df, original)

