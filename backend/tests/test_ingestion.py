
from pathlib import Path

import pandas as pd
import pytest

from backend.app.services.ingestion.loader import (
    load_dataset,
    UnsupportedFileTypeError,
    EmptyDatasetError,
    DataIngestionError,
)


# Project test data directory
DATA_DIR = (
    Path(__file__).resolve().parents[2]
    / "sample_data"
    / "nexus_bi_retail_test_foundation"
)


# TEST 1: Load clean CSV
def test_load_clean_csv():

    file_path = DATA_DIR / "retail_sales_clean.csv"

    dataframe = load_dataset(file_path)

    assert isinstance(dataframe, pd.DataFrame)
    assert dataframe.shape == (5000, 17)


# TEST 2: Load clean Excel
def test_load_clean_excel():

    file_path = DATA_DIR / "retail_sales_clean.xlsx"

    dataframe = load_dataset(file_path)

    assert isinstance(dataframe, pd.DataFrame)
    assert dataframe.shape == (5000, 17)


# TEST 3: Load messy CSV
def test_load_messy_csv():

    file_path = DATA_DIR / "retail_sales_messy.csv"

    dataframe = load_dataset(file_path)

    assert isinstance(dataframe, pd.DataFrame)
    assert dataframe.shape == (5010, 17)


# TEST 4: File does not exist
def test_file_not_found():

    file_path = DATA_DIR / "missing_file.csv"

    with pytest.raises(FileNotFoundError):
        load_dataset(file_path)


# TEST 5: Unsupported file format
def test_unsupported_file_format(tmp_path):

    file_path = tmp_path / "sample.pdf"
    file_path.write_text("This is a test file.")

    with pytest.raises(UnsupportedFileTypeError):
        load_dataset(file_path)


# TEST 6: Empty CSV file
def test_empty_csv(tmp_path):

    file_path = tmp_path / "empty.csv"
    file_path.write_text("")

    with pytest.raises(EmptyDatasetError):
        load_dataset(file_path)


# TEST 7: CSV with headers but no data rows
def test_csv_with_headers_only(tmp_path):

    file_path = tmp_path / "headers_only.csv"
    file_path.write_text("Name,Age,City\n")

    with pytest.raises(EmptyDatasetError):
        load_dataset(file_path)


# TEST 8: Path is a directory, not a file
def test_path_is_directory(tmp_path):

    directory_path = tmp_path / "sample_folder"
    directory_path.mkdir()

    with pytest.raises(DataIngestionError):
        load_dataset(directory_path)
# TEST 9: Normalize Excel Restocked values
# TEST 9: Normalize Excel Restocked values
def test_excel_restocked_values_are_normalized(tmp_path):

    file_path = tmp_path / "restocked.xlsx"

    dataframe = pd.DataFrame({
        "Record_ID": [1, 2, 3, 4, 5],
        "Restocked": [True, False, 1, 0, None]
    })

    dataframe.to_excel(file_path, index=False)

    loaded = load_dataset(file_path)

    assert len(loaded) == 5

    assert loaded["Restocked"].iloc[0] == True
    assert loaded["Restocked"].iloc[1] == False
    assert loaded["Restocked"].iloc[2] == True
    assert loaded["Restocked"].iloc[3] == False
    assert pd.isna(loaded["Restocked"].iloc[4])


# TEST 10: Normalize CSV Restocked values
def test_csv_restocked_values_are_normalized(tmp_path):

    file_path = tmp_path / "restocked.csv"

    dataframe = pd.DataFrame({
        "Restocked": [True, False, 1, 0]
    })

    dataframe.to_csv(file_path, index=False)

    loaded = load_dataset(file_path)

    assert loaded["Restocked"].tolist() == [
        True,
        False,
        True,
        False,
    ]