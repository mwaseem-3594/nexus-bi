import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.dependencies import require_roles
from backend.app.models import AnalysisRun, OrganizationMembership
from backend.app.schemas.ask_nexus import (
    AskNexusRequest,
    AskNexusResponse,
)
from backend.app.services.ask_nexus import answer_question


logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/{analysis_id}/ask",
    response_model=AskNexusResponse,
)
def ask_nexus(
    analysis_id: str,
    request: AskNexusRequest,
    db: Session = Depends(get_db),
    membership: OrganizationMembership = Depends(
        require_roles("admin", "analyst", "viewer")
    ),
):
    """Answer a business question using one saved analysis."""

    analysis_run = (
        db.query(AnalysisRun)
        .filter(
            AnalysisRun.analysis_id == analysis_id,
            AnalysisRun.organization_id == membership.organization_id,
        )
        .first()
    )

    if analysis_run is None:
        raise HTTPException(
            status_code=404,
            detail="Analysis history record not found.",
        )

    if analysis_run.status != "success":
        raise HTTPException(
            status_code=409,
            detail="Questions can only be asked about successful analyses.",
        )

    if not isinstance(analysis_run.result, dict):
        raise HTTPException(
            status_code=409,
            detail="Saved analysis result is missing or invalid.",
        )

    try:
        result = answer_question(
            question=request.question,
            result=analysis_run.result,
        )

    except (ValidationError, TypeError, ValueError):
        logger.warning(
            "Ask Nexus rejected an invalid saved analysis: %s",
            analysis_id,
        )
        raise HTTPException(
            status_code=409,
            detail="Saved analysis result is invalid or incomplete.",
        )

    return AskNexusResponse(
        analysis_id=analysis_run.analysis_id,
        question=result["question"],
        answered=result["answered"],
        answer=result["answer"],
        evidence=result["evidence"],
    )
