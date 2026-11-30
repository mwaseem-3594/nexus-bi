from pydantic import BaseModel, ConfigDict, Field


class ValueCountSchema(BaseModel):
    """A value and how often it appears in a column."""

    model_config = ConfigDict(extra="forbid")

    value: str | int | float | bool | None
    count: int = Field(ge=0)


class NumericStatisticsSchema(BaseModel):
    """Statistical information for a numeric column."""

    model_config = ConfigDict(extra="forbid")

    min: float | int | None = None
    max: float | int | None = None
    mean: float | None = None
    median: float | None = None
    std: float | None = None


class DatetimeStatisticsSchema(BaseModel):
    """Date range information for a datetime column."""

    model_config = ConfigDict(extra="forbid")

    minimum_date: str | None = None
    maximum_date: str | None = None


class ColumnProfileSchema(BaseModel):
    """Profile information for one dataset column."""

    model_config = ConfigDict(extra="forbid")

    column_name: str
    data_type: str
    missing_count: int = Field(ge=0)
    missing_percentage: float = Field(ge=0, le=100)
    unique_count: int = Field(ge=0)

    statistics: (
        NumericStatisticsSchema
        | DatetimeStatisticsSchema
        | None
    ) = None

    value_counts: list[ValueCountSchema] | None = None
    top_values: list[ValueCountSchema] | None = None


class DatasetProfileSchema(BaseModel):
    """Complete profile of an uploaded dataset."""

    model_config = ConfigDict(extra="forbid")

    row_count: int = Field(ge=0)
    column_count: int = Field(ge=0)
    duplicate_row_count: int = Field(ge=0)
    columns: list[ColumnProfileSchema]
