
import logging
import tempfile
from pathlib import Path

from backend.app.core.limits import (
    MAX_FILE_SIZE,
    UPLOAD_CHUNK_SIZE,
)
from pydantic import ValidationError

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
)
from fastapi.encoders import jsonable_encoder
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.config import DATASETS_DIR, STORAGE_DIR
from backend.app.core.database import get_db
from backend.app.core.dependencies import require_roles

from backend.app.models import (
    AnalysisRun,
    Dataset,
    OrganizationMembership,
)

from backend.app.schemas.analysis import DatasetAnalysisResponse
from backend.app.schemas.analysis_history import (
    AnalysisHistoryItemSchema,
    AnalysisHistoryDetailSchema,
    AnalysisHistoryListResponse,
    AnalysisHistoryDetailResponse,
)

from backend.app.services.pipeline.analyzer import analyze_file
from backend.app.services.ingestion.loader import (
    DataIngestionError,
    UnsupportedFileTypeError,
    EmptyDatasetError,
)


logger = logging.getLogger(__name__)

router = APIRouter()


ALLOWED_EXTENSIONS = {".csv", ".xlsx"}

def check_report_availability(
    analysis_run: AnalysisRun,
) -> tuple[bool, str | None]:
    """Check whether an analysis can generate a Business Performance Report."""

    if analysis_run.status != "success":
        return False, "Analysis was not successful."

    result = analysis_run.result

    if not isinstance(result, dict):
        return False, "Saved analysis result is missing or invalid."

    try:
        analysis = DatasetAnalysisResponse.model_validate(result)

    except (ValidationError, TypeError, ValueError):
        return False, "Saved analysis result is invalid or incomplete."

    if analysis.status != "success":
        return False, "Saved analysis did not complete successfully."

    if analysis.metrics is None:
        return (
            False,
            "Business Performance Reports are only available for retail-compatible analyses.",
        )

    if analysis.data_quality is None:
        return (
            False,
            "Saved analysis is missing its data quality report. "
            "Please run the analysis again.",
        )

    return True, None


# --------------------------------------------------
# SAVE ANALYSIS HISTORY
# --------------------------------------------------

def save_analysis_history(
    db: Session,
    organization_id: str,
    source_filename: str,
    file_size_bytes: int | None,
    result: dict,
    dataset_id: str | None = None,
):
    """Save an analysis result for the current organization."""

    status = result.get("status")

    if status not in {"success", "failed"}:
        raise ValueError("Invalid analysis status.")

    analysis_run = AnalysisRun(
        organization_id=organization_id,
        dataset_id=dataset_id,
        source_filename=source_filename[:255],
        file_size_bytes=file_size_bytes,
        status=status,
        result=jsonable_encoder(result),
        error_message=(
            str(result.get("message", "Analysis failed."))
            if status == "failed"
            else None
        ),
    )

    try:
        db.add(analysis_run)
        db.commit()
        db.refresh(analysis_run)

        return analysis_run

    except Exception:
        db.rollback()

        logger.exception("Could not save analysis history.")

        raise HTTPException(
            status_code=500,
            detail="Analysis completed, but its history could not be saved.",
        )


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
    db: Session = Depends(get_db),
    membership: OrganizationMembership = Depends(
        require_roles("admin", "analyst")
    ),
):
    """Analyze a temporary CSV or Excel upload."""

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
                    chunk = await file.read(UPLOAD_CHUNK_SIZE)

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

            filename = Path(file.filename).name

            result["file_name"] = filename
            result["file_size_bytes"] = file_size

            save_analysis_history(
                db=db,
                organization_id=membership.organization_id,
                source_filename=filename,
                file_size_bytes=file_size,
                result=result,
            )

            return result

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
    """Analyze a stored dataset belonging to the organization."""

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

        result["dataset_id"] = dataset.dataset_id
        result["file_name"] = dataset.original_filename
        result["file_size_bytes"] = dataset.file_size_bytes

        save_analysis_history(
            db=db,
            organization_id=membership.organization_id,
            source_filename=dataset.original_filename,
            file_size_bytes=dataset.file_size_bytes,
            result=result,
            dataset_id=dataset.dataset_id,
        )

        return result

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


# --------------------------------------------------
# 3. LIST ANALYSIS HISTORY
# ALL ROLES
# --------------------------------------------------

@router.get(
    "/analysis-history",
    response_model=AnalysisHistoryListResponse,
)
def list_analysis_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    dataset_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    membership: OrganizationMembership = Depends(
        require_roles("admin", "analyst", "viewer")
    ),
):
    """Retrieve paginated analysis history for the organization."""

    filters = [
        AnalysisRun.organization_id == membership.organization_id
    ]

    if dataset_id is not None:
        filters.append(AnalysisRun.dataset_id == dataset_id)

    total_analyses = (
        db.query(func.count(AnalysisRun.analysis_id))
        .filter(*filters)
        .scalar()
    ) or 0

    total_pages = (
        total_analyses + page_size - 1
    ) // page_size

    offset = (page - 1) * page_size

    analyses = (
        db.query(AnalysisRun)
        .filter(*filters)
        .order_by(
            AnalysisRun.created_at.desc(),
            AnalysisRun.analysis_id.desc(),
        )
        .offset(offset)
        .limit(page_size)
        .all()
    )

    
    history_items = []

    for analysis_run in analyses:
        report_available, unavailable_reason = (
            check_report_availability(analysis_run)
        )

        item = AnalysisHistoryItemSchema.model_validate(analysis_run)

        item.report_available = report_available
        item.report_unavailable_reason = unavailable_reason

        history_items.append(item)

    return {
        "status": "success",
        "message": "Analysis history retrieved successfully.",
        "data": {
            "total_analyses": total_analyses,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "analyses": history_items,
        },
    }



# --------------------------------------------------
# 4. GET ANALYSIS HISTORY DETAILS
# ALL ROLES
# --------------------------------------------------

@router.get(
    "/analysis-history/{analysis_id}",
    response_model=AnalysisHistoryDetailResponse,
)
def get_analysis_history(
    analysis_id: str,
    db: Session = Depends(get_db),
    membership: OrganizationMembership = Depends(
        require_roles("admin", "analyst", "viewer")
    ),
):
    """Retrieve one analysis result belonging to the organization."""

    analysis = (
        db.query(AnalysisRun)
        .filter(
            AnalysisRun.analysis_id == analysis_id,
            AnalysisRun.organization_id == membership.organization_id,
        )
        .first()
    )

    if analysis is None:
        raise HTTPException(
            status_code=404,
            detail="Analysis history record not found.",
        )

    
    report_available, unavailable_reason = (
        check_report_availability(analysis)
    )

    analysis_item = AnalysisHistoryDetailSchema.model_validate(analysis)

    analysis_item.report_available = report_available
    analysis_item.report_unavailable_reason = unavailable_reason

    return {
        "status": "success",
        "message": "Analysis history details retrieved successfully.",
        "data": {
            "analysis": analysis_item,
        },
    }

