
import logging
import re

from fastapi import Response

from backend.app.services.reports.pdf_generator import (
    generate_business_performance_pdf,
)

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.dependencies import require_roles

from backend.app.models import AnalysisRun, OrganizationMembership

from backend.app.schemas.analysis import DatasetAnalysisResponse
from backend.app.schemas.reports import BusinessPerformanceReportSchema

from backend.app.services.reports.generator import (
    generate_business_performance_report,
)


logger = logging.getLogger(__name__)

router = APIRouter()


@router.get(
    "/{analysis_id}",
    response_model=BusinessPerformanceReportSchema,
)
def get_business_performance_report(
    analysis_id: str,
    db: Session = Depends(get_db),
    membership: OrganizationMembership = Depends(
        require_roles("admin", "analyst", "viewer")
    ),
):
    """Generate a business performance report from saved analysis."""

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

    if analysis.status != "success":
        raise HTTPException(
            status_code=409,
            detail="Cannot generate a report from a failed analysis.",
        )

    if not analysis.result:
        raise HTTPException(
            status_code=409,
            detail="Saved analysis result is not available.",
        )

    try:
        validated_analysis = DatasetAnalysisResponse.model_validate(
            analysis.result
        )

        if validated_analysis.metrics is None:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Business performance reports are only available "
                    "for retail-compatible analyses."
                ),
            )
        if validated_analysis.data_quality is None:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Saved analysis is missing its data quality report. "
                    "Please run the analysis again."
                ),
            )

        report = generate_business_performance_report(
            analysis_data=analysis.result,
            analysis_id=analysis.analysis_id,
            dataset_id=(
                str(analysis.dataset_id)
                if analysis.dataset_id is not None
                else None
            ),
            source_filename=analysis.source_filename,
        )

        return report

    except HTTPException:
        raise

    except ValidationError:
        logger.exception(
            "Invalid saved analysis result for analysis ID %s",
            analysis_id,
        )
        raise HTTPException(
            status_code=500,
            detail="Saved analysis data is invalid. Report could not be generated.",
        )

    except Exception:
        logger.exception(
            "Business performance report generation failed for analysis ID %s",
            analysis_id,
        )
        raise HTTPException(
            status_code=500,
            detail="Report generation failed due to an internal error.",
        )
@router.get("/{analysis_id}/pdf")
def download_business_performance_pdf(
    analysis_id: str,
    db: Session = Depends(get_db),
    membership: OrganizationMembership = Depends(
        require_roles("admin", "analyst", "viewer")
    ),
):
    """Download a PDF version of a saved business performance report."""

    # Reuse the existing report endpoint's organization checks
    # and saved-analysis validation.
    report = get_business_performance_report(
        analysis_id=analysis_id,
        db=db,
        membership=membership,
    )

    try:
        pdf_bytes = generate_business_performance_pdf(report)

    except Exception:
        logger.exception(
            "PDF generation failed for analysis ID %s",
            analysis_id,
        )

        raise HTTPException(
            status_code=500,
            detail="PDF report generation failed.",
        )

    # Create a safe filename from the original dataset filename.
    original_name = report.source_filename.rsplit(".", 1)[0]
    safe_name = re.sub(
        r"[^A-Za-z0-9_-]+",
        "-",
        original_name,
    ).strip("-_")

    if not safe_name:
        safe_name = "business-report"

    filename = f"{safe_name}-business-performance-report.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )