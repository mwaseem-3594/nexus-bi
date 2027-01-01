import csv
import numbers
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from backend.app.core.limits import (
    MAX_FILE_SIZE,
    MAX_DATASET_ROWS,
    MAX_DATASET_COLUMNS,
    MAX_DATASET_CELLS,
    MAX_XLSX_UNCOMPRESSED_SIZE,
)


class DataIngestionError(Exception):
    """Base exception for data ingestion errors."""


class UnsupportedFileTypeError(DataIngestionError):
    """Raised when a file format is not supported."""


class EmptyDatasetError(DataIngestionError):
    """Raised when a file contains no usable rows."""


def normalize_restocked(value):
    """Normalize Boolean values from CSV and Excel files."""

    if isinstance(value, (bool, np.bool_)):
        return bool(value)

    if isinstance(value, numbers.Real) and value in (0, 1):
        return bool(value)

    if isinstance(value, str):
        normalized = value.strip().lower()

        if normalized in ("true", "1", "1.0"):
            return True

        if normalized in ("false", "0", "0.0"):
            return False

    return value


def _validate_file_size(path: Path) -> None:
    if path.stat().st_size > MAX_FILE_SIZE:
        raise DataIngestionError(
            "File too large. Maximum size is 25 MB."
        )


def _validate_dataset_dimensions(
    row_count: int,
    column_count: int,
    cell_count: int,
) -> None:
    if row_count > MAX_DATASET_ROWS:
        raise DataIngestionError(
            f"Dataset exceeds the maximum of "
            f"{MAX_DATASET_ROWS:,} rows."
        )

    if column_count > MAX_DATASET_COLUMNS:
        raise DataIngestionError(
            f"Dataset exceeds the maximum of "
            f"{MAX_DATASET_COLUMNS:,} columns."
        )

    if cell_count > MAX_DATASET_CELLS:
        raise DataIngestionError(
            f"Dataset exceeds the maximum of "
            f"{MAX_DATASET_CELLS:,} cells."
        )


def _validate_csv(path: Path) -> str:
    """Validate CSV dimensions before loading it into Pandas."""

    for encoding in ("utf-8-sig", "cp1252"):
        try:
            with path.open(
                "r",
                encoding=encoding,
                newline="",
            ) as csv_file:
                reader = csv.reader(csv_file)

                header = None

                for row in reader:
                    if row:
                        header = row
                        break

                if header is None:
                    return encoding

                column_count = len(header)

                _validate_dataset_dimensions(
                    0,
                    column_count,
                    column_count,
                )

                row_count = 0

                for row in reader:
                    if not row:
                        continue

                    if len(row) > column_count:
                        raise DataIngestionError(
                            "CSV contains rows with more columns "
                            "than its header."
                        )

                    row_count += 1

                    _validate_dataset_dimensions(
                        row_count,
                        column_count,
                        (row_count + 1) * column_count,
                    )

            return encoding

        except UnicodeDecodeError:
            if encoding == "cp1252":
                raise DataIngestionError(
                    "Unable to decode the CSV file."
                )

        except csv.Error as error:
            raise DataIngestionError(
                "Unable to parse the CSV file. "
                "Please check its structure."
            ) from error

    return "utf-8-sig"


def _validate_xlsx_archive(path: Path) -> None:
    """Reject Excel files whose expanded archive is excessively large."""
    with zipfile.ZipFile(path) as archive:
        total_uncompressed_size = sum(
            item.file_size for item in archive.infolist()
        )

    if total_uncompressed_size > MAX_XLSX_UNCOMPRESSED_SIZE:
        raise DataIngestionError(
            "Excel file is too large after extraction. "
            "Maximum expanded size is 128 MB."
        )



def _validate_xlsx_dimensions(path: Path, sheet_name: str | int) -> None:
    """Validate actual worksheet dimensions before Pandas loads the file."""
    workbook = load_workbook(path, read_only=True, data_only=True)

    try:
        if isinstance(sheet_name, int):
            if sheet_name < 0 or sheet_name >= len(workbook.worksheets):
                raise DataIngestionError(
                    f"Worksheet index {sheet_name} does not exist."
                )
            worksheet = workbook.worksheets[sheet_name]
        else:
            if sheet_name not in workbook.sheetnames:
                raise DataIngestionError(
                    f"Worksheet '{sheet_name}' does not exist."
                )
            worksheet = workbook[sheet_name]

        # Recalculate dimensions from worksheet XML instead of trusting
        # potentially inaccurate stored dimension metadata.
        worksheet.calculate_dimension(force=True)

        row_count = worksheet.max_row or 0
        column_count = worksheet.max_column or 0
        data_rows = max(row_count - 1, 0)

        _validate_dataset_dimensions(
            data_rows,
            column_count,
            row_count * column_count,
        )
    finally:
        workbook.close()



def load_dataset(
    file_path: str | Path,
    sheet_name: str | int = 0,
) -> pd.DataFrame:
    """
    Load a CSV or Excel file into a Pandas DataFrame.

    Parameters:
        file_path: Location of the uploaded dataset.
        sheet_name: Excel worksheet name or index.

    Returns:
        A validated Pandas DataFrame.

    Raises:
        FileNotFoundError: If the file does not exist.
        DataIngestionError: If the file is invalid or exceeds limits.
        UnsupportedFileTypeError: If the format is unsupported.
        EmptyDatasetError: If the dataset contains no data rows.
    """

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    if not path.is_file():
        raise DataIngestionError(
            f"The provided path is not a file: {path}"
        )

    extension = path.suffix.lower()

    if extension not in {".csv", ".xlsx"}:
        raise UnsupportedFileTypeError(
            f"Unsupported file format: {extension}. "
            "Please upload a CSV or XLSX file."
        )

    try:
        _validate_file_size(path)

        if extension == ".csv":
            encoding = _validate_csv(path)

            dataframe = pd.read_csv(
                path,
                encoding=encoding,
            )

        else:
            _validate_xlsx_archive(path)
            _validate_xlsx_dimensions(path, sheet_name)

            dataframe = pd.read_excel(
                path,
                sheet_name=sheet_name,
                engine="openpyxl",
            )

    except pd.errors.EmptyDataError as error:
        raise EmptyDatasetError(
            "The CSV file is empty."
        ) from error

    except pd.errors.ParserError as error:
        raise DataIngestionError(
            "Unable to parse the CSV file. "
            "Please check its structure."
        ) from error

    except (
        zipfile.BadZipFile,
        InvalidFileException,
        OSError,
        ValueError,
        ImportError,
        RuntimeError,
        KeyError,
    ) as error:
        raise DataIngestionError(
            "Unable to read the uploaded file. "
            "Please check the file and try again."
        ) from error

    if dataframe.empty:
        raise EmptyDatasetError(
            "The file contains no data rows."
        )

    _validate_dataset_dimensions(
        len(dataframe),
        len(dataframe.columns),
        (len(dataframe) + 1) * len(dataframe.columns),
    )

    if "Restocked" in dataframe.columns:
        dataframe["Restocked"] = dataframe[
            "Restocked"
        ].map(normalize_restocked)

    return dataframe
