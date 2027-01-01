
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


# TEST 11: Load CSV with UTF-8 characters
def test_load_utf8_csv(tmp_path):

    file_path = tmp_path / "utf8.csv"

    file_path.write_text(
        "Name,City\nAli,Lahore\nAhmed,Peshawar\n",
        encoding="utf-8",
    )

    loaded = load_dataset(file_path)

    assert loaded.shape == (2, 2)
    assert loaded["Name"].tolist() == ["Ali", "Ahmed"]


# TEST 12: Load CSV with CP1252 encoding
def test_load_cp1252_csv(tmp_path):

    file_path = tmp_path / "cp1252.csv"

    file_path.write_bytes(
        "Name,City\nJosé,Lahore\n".encode("cp1252")
    )

    loaded = load_dataset(file_path)

    assert loaded.shape == (1, 2)
    assert loaded["Name"].iloc[0] == "José"


# TEST 13: Reject corrupted Excel file
def test_corrupted_excel_file(tmp_path):

    file_path = tmp_path / "corrupted.xlsx"
    file_path.write_text("This is not a valid Excel file.")

    with pytest.raises(DataIngestionError):
        load_dataset(file_path)


# TEST 14: Reject invalid Excel worksheet
def test_invalid_excel_sheet(tmp_path):

    file_path = tmp_path / "sample.xlsx"

    dataframe = pd.DataFrame({
        "Name": ["Ali", "Ahmed"],
        "Age": [20, 22],
    })

    dataframe.to_excel(file_path, index=False)

    with pytest.raises(DataIngestionError):
        load_dataset(file_path, sheet_name="MissingSheet")


# TEST 15: Reject unsupported XLS format
def test_unsupported_xls_format(tmp_path):

    file_path = tmp_path / "sample.xls"
    file_path.write_text("Test file")

    with pytest.raises(UnsupportedFileTypeError):
        load_dataset(file_path)


# INGESTION LIMIT REGRESSION TESTS

def test_csv_rejects_too_many_columns(tmp_path, monkeypatch):
    from backend.app.services.ingestion import loader

    monkeypatch.setattr(loader, "MAX_DATASET_COLUMNS", 2)

    file_path = tmp_path / "too_many_columns.csv"
    file_path.write_text(
        "one,two,three\n1,2,3\n",
        encoding="utf-8",
    )

    with pytest.raises(loader.DataIngestionError, match="columns"):
        loader.load_dataset(file_path)


def test_csv_rejects_too_many_rows(tmp_path, monkeypatch):
    from backend.app.services.ingestion import loader

    monkeypatch.setattr(loader, "MAX_DATASET_ROWS", 2)

    file_path = tmp_path / "too_many_rows.csv"
    file_path.write_text(
        "value\n1\n2\n3\n",
        encoding="utf-8",
    )

    with pytest.raises(loader.DataIngestionError, match="rows"):
        loader.load_dataset(file_path)


def test_csv_rejects_too_many_cells(tmp_path, monkeypatch):
    from backend.app.services.ingestion import loader

    monkeypatch.setattr(loader, "MAX_DATASET_CELLS", 4)

    file_path = tmp_path / "too_many_cells.csv"
    file_path.write_text(
        "one,two\n1,2\n3,4\n",
        encoding="utf-8",
    )

    with pytest.raises(loader.DataIngestionError, match="cells"):
        loader.load_dataset(file_path)


def test_csv_rejects_rows_wider_than_header(tmp_path):
    file_path = tmp_path / "irregular.csv"
    file_path.write_text(
        "one,two\n1,2,3\n",
        encoding="utf-8",
    )

    with pytest.raises(DataIngestionError, match="header"):
        load_dataset(file_path)


def test_xlsx_rejects_excessive_expanded_size(tmp_path, monkeypatch):
    import zipfile

    from backend.app.services.ingestion import loader

    monkeypatch.setattr(
        loader,
        "MAX_XLSX_UNCOMPRESSED_SIZE",
        20,
    )

    file_path = tmp_path / "expanded.xlsx"

    with zipfile.ZipFile(
        file_path,
        "w",
        compression=zipfile.ZIP_STORED,
    ) as archive:
        archive.writestr("content.xml", b"x" * 21)

    with pytest.raises(
        loader.DataIngestionError,
        match="expanded size",
    ):
        loader.load_dataset(file_path)

# NEXUS BI XLSX DIMENSION REGRESSION TESTS

def test_xlsx_rejects_too_many_rows(tmp_path, monkeypatch):
    import pandas as pd
    from backend.app.services.ingestion import loader

    monkeypatch.setattr(loader, "MAX_DATASET_ROWS", 2)

    file_path = tmp_path / "too_many_rows.xlsx"
    pd.DataFrame({
        "Product": ["A", "B", "C"],
        "Sales": [10, 20, 30],
    }).to_excel(file_path, index=False)

    with pytest.raises(loader.DataIngestionError, match="(?i)rows"):
        loader._validate_xlsx_dimensions(file_path, 0)


def test_xlsx_rejects_too_many_columns(tmp_path, monkeypatch):
    import pandas as pd
    from backend.app.services.ingestion import loader

    monkeypatch.setattr(loader, "MAX_DATASET_COLUMNS", 2)

    file_path = tmp_path / "too_many_columns.xlsx"
    pd.DataFrame({
        "Product": ["A"],
        "Sales": [10],
        "Region": ["North"],
    }).to_excel(file_path, index=False)

    with pytest.raises(loader.DataIngestionError, match="(?i)columns"):
        loader._validate_xlsx_dimensions(file_path, 0)


def test_xlsx_rejects_too_many_cells(tmp_path, monkeypatch):
    import pandas as pd
    from backend.app.services.ingestion import loader

    monkeypatch.setattr(loader, "MAX_DATASET_CELLS", 4)

    file_path = tmp_path / "too_many_cells.xlsx"
    pd.DataFrame({
        "Product": ["A", "B"],
        "Sales": [10, 20],
    }).to_excel(file_path, index=False)

    with pytest.raises(loader.DataIngestionError, match="(?i)cells"):
        loader._validate_xlsx_dimensions(file_path, 0)

def test_xlsx_rejects_corrupt_archive(tmp_path):
    file_path = tmp_path / "corrupt.xlsx"
    file_path.write_bytes(b"This is not a valid Excel archive.")

    with pytest.raises(DataIngestionError, match="Unable to read the uploaded file"):
        load_dataset(file_path)


def test_unexpected_file_read_error_does_not_expose_internal_path(
    tmp_path,
    monkeypatch,
):
    from backend.app.services.ingestion import loader as ingestion_loader

    dataset = tmp_path / "sensitive_dataset.csv"
    dataset.write_text(
        "Order_ID,Amount\n1,100\n",
        encoding="utf-8",
    )

    sensitive_path = r"D:\Internal\NexusBI\private\database"

    def raise_os_error(*args, **kwargs):
        raise OSError(f"Access denied: {sensitive_path}")

    monkeypatch.setattr(
        ingestion_loader.pd,
        "read_csv",
        raise_os_error,
    )

    with pytest.raises(ingestion_loader.DataIngestionError) as exc_info:
        ingestion_loader.load_dataset(dataset)

    assert str(exc_info.value) == (
        "Unable to read the uploaded file. "
        "Please check the file and try again."
    )
    assert sensitive_path not in str(exc_info.value)
    assert isinstance(exc_info.value.__cause__, OSError)
    assert sensitive_path in str(exc_info.value.__cause__)