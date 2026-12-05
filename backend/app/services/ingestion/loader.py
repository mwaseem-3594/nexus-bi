
from pathlib import Path
import numbers
import zipfile

import numpy as np
import pandas as pd
from openpyxl.utils.exceptions import InvalidFileException


class DataIngestionError(Exception):
    """Base exception for data ingestion errors."""


class UnsupportedFileTypeError(DataIngestionError):
    """Raised when a file format is not supported."""


class EmptyDatasetError(DataIngestionError):
    """Raised when a file contains no usable rows."""


def normalize_restocked(value):
    """
    Normalize Boolean values from CSV and Excel files.

    Recognized values:
        True / 1 / "true" / "1"   -> True
        False / 0 / "false" / "0" -> False

    Missing and invalid values remain unchanged.
    """

    # Handle actual Boolean values.
    if isinstance(value, (bool, np.bool_)):
        return bool(value)

    # Handle numeric values.
    if isinstance(value, numbers.Real) and value in (0, 1):
        return bool(value)

    # Handle string values.
    if isinstance(value, str):
        normalized = value.strip().lower()

        if normalized in ("true", "1", "1.0"):
            return True

        if normalized in ("false", "0", "0.0"):
            return False

    # Keep missing or invalid values unchanged.
    return value


def load_dataset(
    file_path: str | Path,
    sheet_name: str | int = 0
) -> pd.DataFrame:
    """
    Load a CSV or Excel file into a Pandas DataFrame.

    Parameters:
        file_path: Location of the uploaded file.
        sheet_name: Excel worksheet name or index (default: first sheet).

    Returns:
        A Pandas DataFrame containing the dataset.

    Raises:
        FileNotFoundError: If the file does not exist.
        DataIngestionError: If the file cannot be read.
        UnsupportedFileTypeError: If the format is unsupported.
        EmptyDatasetError: If the dataset contains no rows.
    """

    # 1. Convert the input into a Path object.
    path = Path(file_path)

    # 2. Check whether the file exists.
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    # 3. Check whether the path points to a file.
    if not path.is_file():
        raise DataIngestionError(
            f"The provided path is not a file: {path}"
        )

    # 4. Identify the file extension.
    extension = path.suffix.lower()

    # 5. Validate supported formats.
    if extension not in [".csv", ".xlsx"]:
        raise UnsupportedFileTypeError(
            f"Unsupported file format: {extension}. "
            "Please upload a CSV or XLSX file."
        )

    try:

        # 6. Load CSV files.
        if extension == ".csv":

            try:
                dataframe = pd.read_csv(
                    path,
                    encoding="utf-8-sig"
                )

            except UnicodeDecodeError:
                # Try another common encoding.
                dataframe = pd.read_csv(
                    path,
                    encoding="cp1252"
                )

        # 7. Load Excel files.
        else:

            dataframe = pd.read_excel(
                path,
                sheet_name=sheet_name,
                engine="openpyxl"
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
        ImportError
    ) as error:
        raise DataIngestionError(
            f"Unable to read the file: {error}"
        ) from error

    # 8. Normalize Restocked consistently for CSV and Excel.
    if "Restocked" in dataframe.columns:
        dataframe["Restocked"] = dataframe[
            "Restocked"
        ].map(normalize_restocked)

    # 9. Check whether the dataset contains rows.
    if dataframe.empty:
        raise EmptyDatasetError(
            "The file contains no data rows."
        )

    # 10. Return the loaded dataset.
    return dataframe
