from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DataQualityIssueSchema(BaseModel):
    """One general data-quality issue."""

    model_config = ConfigDict(extra="forbid")

    severity: Literal["error", "warning"]
    code: str
    message: str
    count: int = Field(ge=0)
    column_name: str | None = None
    row_numbers: list[int]


class DataQualityReportSchema(BaseModel):
    """General data-quality report."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["passed", "warning", "failed"]
    row_count: int = Field(ge=0)
    column_count: int = Field(ge=0)
    missing_value_count: int = Field(ge=0)
    duplicate_row_count: int = Field(ge=0)
    issues: list[DataQualityIssueSchema]
