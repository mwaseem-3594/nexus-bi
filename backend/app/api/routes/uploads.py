
import logging

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.app.models import Dataset, OrganizationMembership

from backend.app.core.config import DATASETS_DIR, STORAGE_DIR
from backend.app.core.database import get_db
from backend.app.core.dependencies import require_roles

from backend.app.schemas.dataset import (
    DatasetUploadResponse,
    DatasetListResponse,
    DatasetDetailResponse,
    DatasetDeleteResponse,
)

from backend.app.services.ingestion.loader import DataIngestionError

from backend.app.services.storage.dataset_storage import (
    DatasetStorageError,
    FileTooLargeError,
    store_dataset,
)


logger = logging.getLogger(__name__)

router = APIRouter()


# --------------------------------------------------
# 1. UPLOAD DATASET — ADMIN / ANALYST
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
    membership: OrganizationMembership = Depends(
        require_roles("admin", "analyst")
    ),
):
    """Upload a dataset into the authenticated user's organization."""

    try:
        result = await store_dataset(
            file=file,
            organization_id=membership.organization_id,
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
# 2. LIST DATASETS — ALL ROLES
# --------------------------------------------------


@router.get(
    "",
    response_model=DatasetListResponse,
    summary="List datasets",
    description="Retrieve paginated datasets belonging to the current organization.",
)
def list_datasets(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    membership: OrganizationMembership = Depends(
        require_roles("admin", "analyst", "viewer")
    ),
):
    """List datasets belonging to the authenticated user's organization."""

    organization_filter = (
        Dataset.organization_id == membership.organization_id
    )

    # Count all datasets belonging to this organization.
    total_datasets = (
        db.query(func.count(Dataset.dataset_id))
        .filter(organization_filter)
        .scalar()
    )

    total_datasets = total_datasets or 0

    # Calculate the number of available pages.
    total_pages = (
        (total_datasets + page_size - 1) // page_size
    )

    # Calculate how many records to skip.
    offset = (page - 1) * page_size

    # Retrieve only the requested page.
    datasets = (
        db.query(Dataset)
        .filter(organization_filter)
        .order_by(
            Dataset.uploaded_at.desc(),
            Dataset.dataset_id.desc(),
        )
        .offset(offset)
        .limit(page_size)
        .all()
    )

    return {
        "status": "success",
        "message": "Datasets retrieved successfully.",
        "data": {
            "total_datasets": total_datasets,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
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
# 3. GET DATASET DETAILS — ALL ROLES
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
    membership: OrganizationMembership = Depends(
        require_roles("admin", "analyst", "viewer")
    ),
):
    """Retrieve a dataset belonging to the authenticated user's organization."""

    dataset = (
        db.query(Dataset)
        .filter(
            Dataset.dataset_id == dataset_id,
            Dataset.organization_id == membership.organization_id,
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
# 4. DELETE DATASET — ADMIN ONLY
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
    membership: OrganizationMembership = Depends(
        require_roles("admin")
    ),
):
    """Safely delete a dataset belonging to the authenticated organization."""

    dataset = (
        db.query(Dataset)
        .filter(
            Dataset.dataset_id == dataset_id,
            Dataset.organization_id == membership.organization_id,
        )
        .first()
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found.",
        )

    stored_path = (STORAGE_DIR / dataset.storage_path).resolve()
    datasets_root = DATASETS_DIR.resolve()

    try:
        stored_path.relative_to(datasets_root)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail="Invalid dataset storage path.",
        ) from error

    if stored_path.exists() and not stored_path.is_file():
        raise HTTPException(
            status_code=400,
            detail="Stored dataset path is not a file.",
        )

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

    file_deleted = False

    try:
        if stored_path.exists():
            stored_path.unlink()
            file_deleted = True

    except OSError as error:
        logger.error(
            "Dataset record %s was deleted, but its stored file remains "
            "(error type: %s).",
            dataset_id,
            type(error).__name__,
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
