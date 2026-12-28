
import logging
from dataclasses import dataclass
from pathlib import PurePosixPath
from uuid import uuid4

from backend.app.core.limits import MAX_FILE_SIZE, UPLOAD_CHUNK_SIZE

from fastapi import UploadFile
from sqlalchemy.orm import Session

from backend.app.core.config import (
    DATASETS_DIR,
    STORAGE_DIR,
    ensure_storage_directories,
)
from backend.app.models import Dataset
from backend.app.services.ingestion.loader import load_dataset


logger = logging.getLogger(__name__)



ALLOWED_EXTENSIONS = {".csv", ".xlsx"}


class DatasetStorageError(Exception):
    """Base exception for dataset storage errors."""


class FileTooLargeError(DatasetStorageError):
    """Raised when an uploaded file exceeds the size limit."""


@dataclass(frozen=True)
class StoredDatasetResult:
    """Contains the saved dataset and its column names."""

    dataset: Dataset
    columns: list[str]


async def store_dataset(
    file: UploadFile,
    organization_id: str,
    db: Session,
) -> StoredDatasetResult:
    """
    Permanently save an uploaded dataset and its database metadata.

    Every dataset must belong to an organization.
    """

    if not organization_id:
        raise DatasetStorageError(
            "An organization ID is required."
        )

    if not file.filename:
        raise DatasetStorageError(
            "No filename was provided."
        )

    # Normalize Windows and Linux path separators.
    normalized_filename = file.filename.replace("\\", "/")
    original_filename = PurePosixPath(normalized_filename).name

    if not original_filename or original_filename in {".", ".."}:
        raise DatasetStorageError(
            "Invalid filename."
        )

    if len(original_filename) > 255:
        raise DatasetStorageError(
            "Filename cannot exceed 255 characters."
        )

    # Validate the file extension.
    extension = PurePosixPath(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise DatasetStorageError(
            "Unsupported file type. Upload CSV or XLSX."
        )

    ensure_storage_directories()

    # Generate a unique server-controlled filename.
    stored_filename = f"{uuid4().hex}{extension}"
    destination = DATASETS_DIR / stored_filename

    file_size = 0
    committed = False
    file_created = False

    try:
        # Save the uploaded file in chunks.
        # Exclusive creation prevents accidental overwriting.
        with destination.open("xb") as output_file:
            file_created = True

            while True:
                chunk = await file.read(UPLOAD_CHUNK_SIZE)

                if not chunk:
                    break

                file_size += len(chunk)

                if file_size > MAX_FILE_SIZE:
                    raise FileTooLargeError(
                        "File too large. Maximum size is 25 MB."
                    )

                output_file.write(chunk)

        if file_size == 0:
            raise DatasetStorageError(
                "The uploaded file is empty."
            )

        # Read and validate the dataset only once.
        dataframe = load_dataset(destination)

        # Save column names from the first read.
        columns = [
            str(column) for column in dataframe.columns
        ]

        # Save a relative storage path.
        relative_path = destination.relative_to(STORAGE_DIR)

        # Create dataset metadata.
        dataset = Dataset(
            organization_id=organization_id,
            original_filename=original_filename,
            stored_filename=stored_filename,
            storage_path=relative_path.as_posix(),
            file_type=extension.lstrip("."),
            file_size_bytes=file_size,
            row_count=len(dataframe),
            column_count=len(dataframe.columns),
        )

        # Add the dataset to the database transaction.
        db.add(dataset)
        db.flush()

        # Commit the database transaction.
        db.commit()
        committed = True

        # Return metadata and columns without reading the file again.
        return StoredDatasetResult(
            dataset=dataset,
            columns=columns,
        )

    except Exception:
        # Roll back database changes if the commit did not succeed.
        if not committed:
            try:
                db.rollback()

            except Exception:
                logger.exception(
                    "Database rollback failed during dataset upload."
                )

            # Remove only a file created by this upload.
            if file_created:
                try:
                    destination.unlink(missing_ok=True)

                except OSError as error:
                    logger.error(
                        "Could not remove failed dataset upload "
                        "(error type: %s).",
                        type(error).__name__,
                    )

        # Preserve the original exception.
        raise
