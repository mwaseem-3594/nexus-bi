
import pandas as pd
import pytest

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
