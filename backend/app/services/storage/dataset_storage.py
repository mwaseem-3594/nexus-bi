
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy.orm import Session

from backend.app.core.config import (
    DATASETS_DIR,
    STORAGE_DIR,
    ensure_storage_directories,
)
from backend.app.models import Dataset
from backend.app.services.ingestion.loader import load_dataset


MAX_FILE_SIZE = 25 * 1024 * 1024

ALLOWED_EXTENSIONS = {".csv", ".xlsx"}


class DatasetStorageError(Exception):
    """Base exception for dataset storage errors."""


class FileTooLargeError(DatasetStorageError):
    """Raised when an uploaded file exceeds the size limit."""


async def store_dataset(
    file: UploadFile,
    db: Session,
) -> Dataset:
    """
    Permanently save an uploaded dataset and its database metadata.
    """

    if not file.filename:
        raise DatasetStorageError("No filename was provided.")

    # Keep only the original filename, not its directory path.
    original_filename = Path(file.filename).name
    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise DatasetStorageError(
            "Unsupported file type. Upload CSV or XLSX."
        )

    ensure_storage_directories()

    # Generate a safe, unique filename.
    stored_filename = f"{uuid4().hex}{extension}"
    destination = DATASETS_DIR / stored_filename

    file_size = 0

    try:
        # Save the uploaded file in chunks.
        with destination.open("wb") as output_file:

            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                file_size += len(chunk)

                if file_size > MAX_FILE_SIZE:
                    raise FileTooLargeError(
                        "File too large. Maximum size is 25 MB."
                    )

                output_file.write(chunk)

        if file_size == 0:
            raise DatasetStorageError("The uploaded file is empty.")

        # Validate the saved file using the existing ingestion engine.
        dataframe = load_dataset(destination)

        # Store a relative path so storage can be moved later.
        relative_path = destination.relative_to(STORAGE_DIR)

        # Create database metadata.
        dataset = Dataset(
            original_filename=original_filename,
            stored_filename=stored_filename,
            storage_path=relative_path.as_posix(),
            file_type=extension.lstrip("."),
            file_size_bytes=file_size,
            row_count=len(dataframe),
            column_count=len(dataframe.columns),
        )

        db.add(dataset)
        db.commit()
        db.refresh(dataset)

        return dataset

    except Exception:
        # Undo database changes if necessary.
        db.rollback()

        # Remove the file if saving or database storage failed.
        destination.unlink(missing_ok=True)

        raise
