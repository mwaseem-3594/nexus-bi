from pydantic import BaseModel, ConfigDict, Field


class ValidationIssueSchema(BaseModel):
    """One validation error or warning."""

    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    count: int = Field(ge=0)
    row_numbers: list[int]


class DatasetValidationSchema(BaseModel):
    """Complete dataset validation result."""

    model_config = ConfigDict(extra="forbid")

    status: str
    row_count: int = Field(ge=0)
    error_count: int = Field(ge=0)
    warning_count: int = Field(ge=0)
    errors: list[ValidationIssueSchema]
    warnings: list[ValidationIssueSchema]
