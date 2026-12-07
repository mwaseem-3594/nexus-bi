
from pathlib import Path

import pandas as pd
import pytest

from backend.app.services.pipeline import (
    analyze_dataframe,
    analyze_file,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_FOLDER = (
    PROJECT_ROOT
    / "sample_data"
    / "nexus_bi_retail_test_foundation"
)


def test_clean_dataset_pipeline():
    file_path = DATA_FOLDER / "retail_sales_clean.csv"

    result = analyze_file(file_path)

    assert result["status"] == "success"
    assert result["profile"]["row_count"] == 5000
    assert result["validation"]["status"] == "passed"
    assert result["metrics"]["net_revenue"] == 76338445.72
    assert len(result["insights"]) == 11


def test_messy_dataset_stops_pipeline():
    file_path = DATA_FOLDER / "retail_sales_messy.csv"

    result = analyze_file(file_path)

    assert result["status"] == "failed"
    assert result["validation"]["status"] == "failed"
    assert result["metrics"] is None
    assert result["insights"] is None


def test_pipeline_accepts_dataframe():
    file_path = DATA_FOLDER / "retail_sales_clean.csv"
    dataframe = pd.read_csv(file_path)

    result = analyze_dataframe(dataframe)

    assert result["status"] == "success"
    assert result["metrics"]["gross_profit"] == 20986222.73


def test_pipeline_rejects_invalid_input():
    with pytest.raises(TypeError):
        analyze_dataframe("not a dataframe")


def test_file_pipeline_records_filename():
    file_path = DATA_FOLDER / "retail_sales_clean.csv"

    result = analyze_file(file_path)

    assert result["file_name"] == "retail_sales_clean.csv"

