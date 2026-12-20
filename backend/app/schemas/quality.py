from pydantic import BaseModel, ConfigDict, Field


class DataQualityIssueSchema(BaseModel):
    """One data-quality issue detected in a dataset."""

    model_config = ConfigDict(extra="forbid")

    severity: str
    code: str
    message: str
    count: int = Field(ge=0)
    column_name: str | None = None
    row_numbers: list[int]


class DataQualityReportSchema(BaseModel):
    """General-purpose data-quality report."""

    model_config = ConfigDict(extra="forbid")

    status: str
    row_count: int = Field(ge=0)
    column_count: int = Field(ge=0)
    missing_value_count: int = Field(ge=0)
    duplicate_row_count: int = Field(ge=0)
    issues: list[DataQualityIssueSchema]
