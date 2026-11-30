from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.profiling import DatasetProfileSchema
from backend.app.schemas.validation import DatasetValidationSchema
from backend.app.schemas.metrics import SalesMetricsSchema
from backend.app.schemas.insights import BusinessInsightSchema


class DatasetAnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["success", "failed"]
    message: str

    profile: DatasetProfileSchema
    validation: DatasetValidationSchema

    metrics: SalesMetricsSchema | None = None
    insights: list[BusinessInsightSchema] | None = None

    file_name: str | None = None
    file_size_bytes: int | None = Field(default=None, ge=0)
    dataset_id: str | None = None
