
from pathlib import Path

import pandas as pd

from backend.app.services.validation.validator import validate_dataset


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "sample_data" / "nexus_bi_retail_test_foundation"


def load_clean_data():
    return pd.read_csv(DATA_DIR / "retail_sales_clean.csv")


def load_messy_data():
    return pd.read_csv(DATA_DIR / "retail_sales_messy.csv")


def test_clean_dataset_passes():
    df = load_clean_data()

    report = validate_dataset(df)

    assert report["status"] == "passed"
    assert report["error_count"] == 0
    assert report["warning_count"] == 0


def test_messy_dataset_fails():
    df = load_messy_data()

    report = validate_dataset(df)

    assert report["status"] == "failed"
    assert report["error_count"] > 0

    error_codes = {issue["code"] for issue in report["errors"]}

    assert "DUPLICATE_LINE_ID" in error_codes
    assert "INVALID_QUANTITY" in error_codes
    assert "BROKEN_RETURN_REFERENCE" in error_codes


def test_missing_required_column():
    df = load_clean_data().drop(columns=["Product_Name"])

    report = validate_dataset(df)

    assert report["status"] == "failed"
    assert "MISSING_COLUMNS" in {
        issue["code"] for issue in report["errors"]
    }


def test_broken_return_reference():
    df = load_clean_data()

    return_index = df.index[df["Transaction_Type"] == "Return"][0]
    df.loc[return_index, "Original_Line_ID"] = "INVALID-LINE-ID"

    report = validate_dataset(df)

    error_codes = {issue["code"] for issue in report["errors"]}

    assert report["status"] == "failed"
    assert "BROKEN_RETURN_REFERENCE" in error_codes
