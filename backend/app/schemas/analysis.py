from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.quality import DataQualityReportSchema
from backend.app.schemas.profiling import DatasetProfileSchema
from backend.app.schemas.validation import DatasetValidationSchema
from backend.app.schemas.metrics import SalesMetricsSchema
from backend.app.schemas.insights import BusinessInsightSchema

from backend.app.schemas.product_profitability import (
    ProductProfitabilitySchema,
)

from backend.app.schemas.category_profitability import (
    CategoryProfitabilitySchema,
)

from backend.app.schemas.growth import (
    SalesGrowthAnalyticsSchema,
)


class DatasetAnalysisResponse(BaseModel):
    """Complete analysis response returned by Nexus BI."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["success", "failed"]
    message: str

    profile: DatasetProfileSchema
    data_quality: DataQualityReportSchema | None = None
    validation: DatasetValidationSchema

    metrics: SalesMetricsSchema | None = None
    product_profitability: list[ProductProfitabilitySchema] | None = None
    category_profitability: list[CategoryProfitabilitySchema] | None = None
    sales_growth: SalesGrowthAnalyticsSchema | None = None
    insights: list[BusinessInsightSchema] | None = None

    file_name: str | None = None
    file_size_bytes: int | None = Field(default=None, ge=0)
    dataset_id: str | None = None