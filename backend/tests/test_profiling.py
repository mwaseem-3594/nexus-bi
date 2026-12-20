import numpy as np
import pandas as pd
import pytest

from backend.app.services.profiling.profiler import profile_dataset

from backend.app.services.profiling.profiler import (
    profile_dataset,
)


# TEST 1: Basic dataset information
def test_basic_profile():

    dataframe = pd.DataFrame({
        "Name": ["Ali", "Ahmed", "Sara"],
        "Age": [20, 25, 30],
    })

    report = profile_dataset(dataframe)

    assert report["row_count"] == 3
    assert report["column_count"] == 2
    assert report["duplicate_row_count"] == 0


# TEST 2: Missing values
def test_missing_values():

    dataframe = pd.DataFrame({
        "Name": ["Ali", None, "Sara"],
        "Age": [20, 25, None],
    })

    report = profile_dataset(dataframe)

    name_profile = report["columns"][0]
    age_profile = report["columns"][1]

    assert name_profile["missing_count"] == 1
    assert age_profile["missing_count"] == 1


# TEST 3: Numeric statistics
def test_numeric_statistics():

    dataframe = pd.DataFrame({
        "Sales": [100, 200, 300, 400],
    })

    report = profile_dataset(dataframe)

    statistics = report["columns"][0]["statistics"]

    assert statistics["min"] == 100
    assert statistics["max"] == 400
    assert statistics["mean"] == 250
    assert statistics["median"] == 250


# TEST 4: Duplicate rows
def test_duplicate_rows():

    dataframe = pd.DataFrame({
        "Name": ["Ali", "Ahmed", "Ali"],
        "Age": [20, 25, 20],
    })

    report = profile_dataset(dataframe)

    assert report["duplicate_row_count"] == 1


# TEST 5: Categorical top values
def test_categorical_values():

    dataframe = pd.DataFrame({
        "City": [
            "Lahore",
            "Karachi",
            "Lahore",
            "Islamabad",
            "Lahore",
        ]
    })

    report = profile_dataset(dataframe)

    top_values = report["columns"][0]["top_values"]

    assert top_values[0]["value"] == "Lahore"
    assert top_values[0]["count"] == 3


# TEST 6: Invalid input
def test_invalid_input():

    with pytest.raises(TypeError):
        profile_dataset("This is not a DataFrame")


# TEST 7: Empty DataFrame
def test_empty_dataframe():

    dataframe = pd.DataFrame()

    report = profile_dataset(dataframe)

    assert report["row_count"] == 0
    assert report["column_count"] == 0


# TEST 8: Infinite numeric values are excluded from statistics
def test_infinite_numeric_values_are_json_safe():

    dataframe = pd.DataFrame({
        "Sales": [
            100.0,
            200.0,
            float("inf"),
            float("-inf"),
        ]
    })

    report = profile_dataset(dataframe)

    statistics = report["columns"][0]["statistics"]

    assert statistics["min"] == 100.0
    assert statistics["max"] == 200.0
    assert statistics["mean"] == 150.0
    assert statistics["median"] == 150.0

    assert statistics["std"] == pytest.approx(70.710678)


# TEST 9: All-missing numeric column
def test_all_missing_numeric_column():

    dataframe = pd.DataFrame({
        "Sales": pd.Series(
            [float("nan"), float("nan"), float("nan")],
            dtype="float64",
        )
    })

    report = profile_dataset(dataframe)

    statistics = report["columns"][0]["statistics"]

    assert report["row_count"] == 3
    assert report["columns"][0]["missing_count"] == 3

    assert statistics["min"] is None
    assert statistics["max"] is None
    assert statistics["mean"] is None
    assert statistics["median"] is None
    assert statistics["std"] is None


# TEST 10: Business column detection
def test_business_column_detection():

    dataframe = pd.DataFrame({
        "Transaction_Date": ["2026-01-01", "2026-01-02"],
        "Product_Name": ["Laptop", "Mouse"],
        "Category": ["Electronics", "Accessories"],
        "Quantity": [2, 5],
        "Sales": [2000, 500],
        "Profit": [400, 100],
        "Cost_Price": [1600, 400],
        "Customer_ID": ["C001", "C002"],
        "Region": ["Lahore", "Karachi"],
    })

    report = profile_dataset(dataframe)

    detected_roles = {
        column["column_name"]: column["business_role"]
        for column in report["columns"]
    }

    assert detected_roles["Transaction_Date"] == "date"
    assert detected_roles["Product_Name"] == "product"
    assert detected_roles["Category"] == "category"
    assert detected_roles["Quantity"] == "quantity"
    assert detected_roles["Sales"] == "revenue"
    assert detected_roles["Profit"] == "profit"
    assert detected_roles["Cost_Price"] == "cost"
    assert detected_roles["Customer_ID"] == "customer"
    assert detected_roles["Region"] == "region"


# TEST 11: Unknown columns remain unidentified
def test_unknown_business_column():

    dataframe = pd.DataFrame({
        "Custom_Field_XYZ": [10, 20, 30],
    })

    report = profile_dataset(dataframe)

    assert report["columns"][0]["business_role"] is None


# TEST 12: Datetime dtype detection
def test_datetime_column_detection():

    dataframe = pd.DataFrame({
        "Created_At": pd.to_datetime([
            "2026-01-01",
            "2026-01-02",
        ])
    })

    report = profile_dataset(dataframe)

    assert report["columns"][0]["business_role"] == "date"


# TEST 13: Column names are normalized
def test_business_column_name_normalization():

    dataframe = pd.DataFrame({
        "Total Revenue": [1000, 2000],
        "Product-Name": ["Laptop", "Mouse"],
    })

    report = profile_dataset(dataframe)

    detected_roles = {
        column["column_name"]: column["business_role"]
        for column in report["columns"]
    }

    assert detected_roles["Total Revenue"] == "revenue"
    assert detected_roles["Product-Name"] == "product"


# TEST 14: Original DataFrame is not modified
def test_profiling_does_not_modify_dataframe():

    dataframe = pd.DataFrame({
        "Sales": [100, 200],
        "Quantity": [2, 4],
    })

    original_dataframe = dataframe.copy(deep=True)

    profile_dataset(dataframe)

    pd.testing.assert_frame_equal(
        dataframe,
        original_dataframe,
    )

def test_numeric_quartiles_and_iqr():
    dataframe = pd.DataFrame({
        "Sales": [10, 20, 30, 40, 50]
    })

    report = profile_dataset(dataframe)
    statistics = report["columns"][0]["statistics"]

    assert statistics["q1"] == 20
    assert statistics["q2"] == 30
    assert statistics["q3"] == 40
    assert statistics["iqr"] == 20


def test_numeric_outlier_detection():
    dataframe = pd.DataFrame({
        "Sales": [10, 12, 13, 14, 15, 16, 17, 18, 100]
    })

    report = profile_dataset(dataframe)
    statistics = report["columns"][0]["statistics"]

    assert statistics["outlier_count"] == 1
    assert statistics["outlier_percentage"] == pytest.approx(11.11, abs=0.01)
    assert statistics["max"] == 100


def test_numeric_analysis_excludes_infinity():
    dataframe = pd.DataFrame({
        "Sales": [10, 20, 30, np.inf, -np.inf]
    })

    report = profile_dataset(dataframe)
    statistics = report["columns"][0]["statistics"]

    assert statistics["min"] == 10
    assert statistics["max"] == 30
    assert statistics["outlier_count"] == 0


def test_numeric_analysis_handles_all_missing_values():
    dataframe = pd.DataFrame({
        "Sales": [np.nan, np.nan, np.nan]
    })

    report = profile_dataset(dataframe)
    statistics = report["columns"][0]["statistics"]

    assert statistics["min"] is None
    assert statistics["q1"] is None
    assert statistics["q3"] is None
    assert statistics["iqr"] is None
    assert statistics["outlier_count"] == 0
    assert statistics["outlier_percentage"] == 0.0


def test_numeric_analysis_handles_small_dataset():
    dataframe = pd.DataFrame({
        "Sales": [100, 200]
    })

    report = profile_dataset(dataframe)
    statistics = report["columns"][0]["statistics"]

    assert statistics["q1"] == 125
    assert statistics["q2"] == 150
    assert statistics["q3"] == 175
    assert statistics["skewness"] is None
