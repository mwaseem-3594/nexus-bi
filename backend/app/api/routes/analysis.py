
import tempfile
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
)
from sqlalchemy.orm import Session

from backend.app.core.config import DATASETS_DIR, STORAGE_DIR
from backend.app.core.database import get_db
from backend.app.core.dependencies import require_roles
from backend.app.models import Dataset, OrganizationMembership
from backend.app.schemas.analysis import DatasetAnalysisResponse

from backend.app.services.pipeline.analyzer import analyze_file
from backend.app.services.ingestion.loader import (
    DataIngestionError,
    UnsupportedFileTypeError,
    EmptyDatasetError,
)


router = APIRouter()

MAX_FILE_SIZE = 25 * 1024 * 1024
ALLOWED_EXTENSIONS = {".csv", ".xlsx"}


# --------------------------------------------------
# 1. ANALYZE A NEWLY UPLOADED DATASET
# ADMIN / ANALYST ONLY
# --------------------------------------------------

@router.post(
    "/analyze",
    response_model=DatasetAnalysisResponse,
)
async def analyze_uploaded_dataset(
    file: UploadFile = File(...),
    membership: OrganizationMembership = Depends(
        require_roles("admin", "analyst")
    ),
):
    """
    Upload a CSV or Excel file and run the complete Nexus BI
    profiling, validation, metrics, and insights pipeline.
    """

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No filename was provided.",
        )

    extension = Path(file.filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Upload CSV or XLSX.",
        )

    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir) / f"uploaded_file{extension}"

            file_size = 0

            with open(temp_path, "wb") as output_file:

                while True:
                    chunk = await file.read(1024 * 1024)

                    if not chunk:
                        break

                    file_size += len(chunk)

                    if file_size > MAX_FILE_SIZE:
                        raise HTTPException(
                            status_code=413,
                            detail="File too large. Maximum size is 25 MB.",
                        )

                    output_file.write(chunk)

            if file_size == 0:
                raise HTTPException(
                    status_code=400,
                    detail="The uploaded file is empty.",
                )

            result = analyze_file(temp_path)

            result["file_name"] = Path(file.filename).name

            return {
                **result,
                "file_size_bytes": file_size,
            }

    except HTTPException:
        raise

    except UnsupportedFileTypeError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except EmptyDatasetError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except DataIngestionError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    finally:
        await file.close()


# --------------------------------------------------
# 2. ANALYZE AN EXISTING STORED DATASET
# ADMIN / ANALYST ONLY
# --------------------------------------------------

@router.post(
    "/{dataset_id}/analyze",
    response_model=DatasetAnalysisResponse,
)
def analyze_stored_dataset(
    dataset_id: str,
    db: Session = Depends(get_db),
    membership: OrganizationMembership = Depends(
        require_roles("admin", "analyst")
    ),
):
    """
    Analyze a stored dataset belonging to the authenticated organization.
    """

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

    stored_path = (
        STORAGE_DIR / dataset.storage_path
    ).resolve()

    datasets_root = DATASETS_DIR.resolve()

    try:
        stored_path.relative_to(datasets_root)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail="Invalid dataset storage path.",
        ) from error

    if not stored_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Stored dataset file not found.",
        )

    try:
        result = analyze_file(stored_path)

        return {
            **result,
            "dataset_id": dataset.dataset_id,
            "file_name": dataset.original_filename,
        }

    except UnsupportedFileTypeError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except EmptyDatasetError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except DataIngestionError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error
