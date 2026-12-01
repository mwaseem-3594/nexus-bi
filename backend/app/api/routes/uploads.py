
import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.app.models import Dataset

from backend.app.core.config import (
    DATASETS_DIR,
    STORAGE_DIR,
    DEFAULT_ORGANIZATION_ID,
)

from backend.app.core.database import get_db

from backend.app.schemas.dataset import (
    DatasetUploadResponse,
    DatasetListResponse,
    DatasetDetailResponse,
    DatasetDeleteResponse,
)

from backend.app.services.ingestion.loader import (
    DataIngestionError,
)

from backend.app.services.storage.dataset_storage import (
    DatasetStorageError,
    FileTooLargeError,
    store_dataset,
)


logger = logging.getLogger(__name__)

router = APIRouter()


# --------------------------------------------------
# 1. UPLOAD DATASET
# --------------------------------------------------

@router.post(
    "/upload",
    response_model=DatasetUploadResponse,
    summary="Upload a dataset",
    description="Permanently upload a CSV or Excel dataset.",
)
async def upload_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Permanently upload a CSV or Excel dataset."""

    try:
        result = await store_dataset(
            file=file,
            organization_id=DEFAULT_ORGANIZATION_ID,
            db=db,
        )

        dataset = result.dataset
        columns = result.columns

        return {
            "status": "success",
            "message": "Dataset uploaded and stored successfully.",
            "data": {
                "dataset_id": dataset.dataset_id,
                "filename": dataset.original_filename,
                "stored_filename": dataset.stored_filename,
                "file_size_bytes": dataset.file_size_bytes,
                "row_count": dataset.row_count,
                "column_count": dataset.column_count,
                "columns": columns,
            },
        }

    except FileTooLargeError as error:
        raise HTTPException(
            status_code=413,
            detail=str(error),
        ) from error

    except (DatasetStorageError, DataIngestionError) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    finally:
        await file.close()


# --------------------------------------------------
# 2. LIST DATASETS
# --------------------------------------------------

@router.get(
    "",
    response_model=DatasetListResponse,
    summary="List datasets",
    description="Retrieve datasets belonging to the current organization.",
)
def list_datasets(
    db: Session = Depends(get_db),
):
    """Return datasets belonging to the development organization."""

    datasets = (
        db.query(Dataset)
        .filter(
            Dataset.organization_id == DEFAULT_ORGANIZATION_ID
        )
        .order_by(Dataset.uploaded_at.desc())
        .all()
    )

    return {
        "status": "success",
        "message": "Datasets retrieved successfully.",
        "data": {
            "total_datasets": len(datasets),
            "datasets": [
                {
                    "dataset_id": dataset.dataset_id,
                    "filename": dataset.original_filename,
                    "file_type": dataset.file_type,
                    "file_size_bytes": dataset.file_size_bytes,
                    "row_count": dataset.row_count,
                    "column_count": dataset.column_count,
                    "uploaded_at": (
                        dataset.uploaded_at.isoformat()
                        if dataset.uploaded_at
                        else None
                    ),
                }
                for dataset in datasets
            ],
        },
    }


# --------------------------------------------------
# 3. GET DATASET DETAILS
# --------------------------------------------------

@router.get(
    "/{dataset_id}",
    response_model=DatasetDetailResponse,
    summary="Get dataset details",
    description="Retrieve details of a dataset belonging to the current organization.",
)
def get_dataset(
    dataset_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve one dataset belonging to the development organization."""

    dataset = (
        db.query(Dataset)
        .filter(
            Dataset.dataset_id == dataset_id,
            Dataset.organization_id == DEFAULT_ORGANIZATION_ID,
        )
        .first()
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found.",
        )

    return {
        "status": "success",
        "message": "Dataset details retrieved successfully.",
        "data": {
            "dataset": {
                "dataset_id": dataset.dataset_id,
                "filename": dataset.original_filename,
                "stored_filename": dataset.stored_filename,
                "file_type": dataset.file_type,
                "file_size_bytes": dataset.file_size_bytes,
                "row_count": dataset.row_count,
                "column_count": dataset.column_count,
                "uploaded_at": (
                    dataset.uploaded_at.isoformat()
                    if dataset.uploaded_at
                    else None
                ),
            },
        },
    }


# --------------------------------------------------
# 4. DELETE DATASET
# --------------------------------------------------

@router.delete(
    "/{dataset_id}",
    response_model=DatasetDeleteResponse,
    summary="Delete a dataset",
    description="Delete a dataset belonging to the current organization.",
)
def delete_dataset(
    dataset_id: str,
    db: Session = Depends(get_db),
):
    """Safely delete a dataset belonging to the development organization."""

    # Find the dataset within the current organization.
    dataset = (
        db.query(Dataset)
        .filter(
            Dataset.dataset_id == dataset_id,
            Dataset.organization_id == DEFAULT_ORGANIZATION_ID,
        )
        .first()
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found.",
        )

    # Resolve the physical file path.
    stored_path = (STORAGE_DIR / dataset.storage_path).resolve()
    datasets_root = DATASETS_DIR.resolve()

    # Ensure the file belongs to our datasets directory.
    try:
        stored_path.relative_to(datasets_root)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail="Invalid dataset storage path.",
        ) from error

    # Reject unexpected filesystem objects.
    if stored_path.exists() and not stored_path.is_file():
        raise HTTPException(
            status_code=400,
            detail="Stored dataset path is not a file.",
        )

    # First delete the database record.
    try:
        db.delete(dataset)
        db.commit()

    except Exception as error:
        db.rollback()

        logger.exception(
            "Database deletion failed for dataset %s.",
            dataset_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Could not delete the dataset.",
        ) from error

    # Then attempt to delete the physical file.
    file_deleted = False

    try:
        if stored_path.exists():
            stored_path.unlink()
            file_deleted = True

    except OSError:
        logger.exception(
            "Dataset record %s was deleted, but its file remains at %s.",
            dataset_id,
            stored_path,
        )

    return {
        "status": "success",
        "message": "Dataset deletion completed.",
        "data": {
            "dataset_id": dataset_id,
            "file_deleted": file_deleted,
            "database_record_deleted": True,
        },
    }
