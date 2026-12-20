
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class AnalysisHistoryItemSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    analysis_id: str
    dataset_id: str | None = None
    source_filename: str
    file_size_bytes: int | None = None
    status: Literal["success", "failed"]
    error_message: str | None = None
    created_at: datetime

    report_available: bool = False
    report_unavailable_reason: str | None = None


class AnalysisHistoryListDataSchema(BaseModel):
    total_analyses: int
    page: int
    page_size: int
    total_pages: int
    analyses: list[AnalysisHistoryItemSchema]


class AnalysisHistoryListResponse(BaseModel):
    status: Literal["success"]
    message: str
    data: AnalysisHistoryListDataSchema


class AnalysisHistoryDetailSchema(AnalysisHistoryItemSchema):
    result: dict | None = None


class AnalysisHistoryDetailDataSchema(BaseModel):
    analysis: AnalysisHistoryDetailSchema


class AnalysisHistoryDetailResponse(BaseModel):
    status: Literal["success"]
    message: str
    data: AnalysisHistoryDetailDataSchema
