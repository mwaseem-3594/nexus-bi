
from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# 1. VALUE COUNT SCHEMA
# ============================================================

class ValueCountSchema(BaseModel):
    """A value and how often it appears in a column."""

    model_config = ConfigDict(extra="forbid")

    value: str | int | float | bool | None
    count: int = Field(ge=0)


# ============================================================
# 2. CATEGORICAL ANALYSIS SCHEMAS
# ============================================================

class CategoryFrequencySchema(BaseModel):
    """Frequency and percentage of a categorical value."""

    model_config = ConfigDict(extra="forbid")

    value: str
    count: int = Field(ge=0)
    percentage: float = Field(ge=0, le=100)


class CategoricalAnalysisSchema(BaseModel):
    """Detailed analysis of a categorical column."""

    model_config = ConfigDict(extra="forbid")

    unique_category_count: int = Field(ge=0)
    cardinality_ratio: float = Field(ge=0, le=1)
    is_high_cardinality: bool
    rare_category_count: int = Field(ge=0)

    most_frequent_categories: list[CategoryFrequencySchema]
    rare_categories: list[CategoryFrequencySchema]


# ============================================================
# 3. NUMERIC STATISTICS SCHEMA
# ============================================================


class NumericStatisticsSchema(BaseModel):
    """Statistical information for a numeric column."""

    model_config = ConfigDict(extra="forbid")

    # Basic statistics
    min: float | int | None = None
    max: float | int | None = None
    mean: float | None = None
    median: float | None = None
    std: float | None = None

    # Quartiles
    q1: float | None = None
    q2: float | None = None
    q3: float | None = None

    # Interquartile range
    iqr: float | None = None

    # Outlier boundaries
    lower_bound: float | None = None
    upper_bound: float | None = None

    # Outlier information
    outlier_count: int = Field(default=0, ge=0)
    outlier_percentage: float = Field(
        default=0.0,
        ge=0,
        le=100,
    )

    # Distribution shape
    skewness: float | None = None



# ============================================================
# 4. DATETIME STATISTICS SCHEMA
# ============================================================

class DatetimeStatisticsSchema(BaseModel):
    """Date range information for a datetime column."""

    model_config = ConfigDict(extra="forbid")

    minimum_date: str | None = None
    maximum_date: str | None = None


# ============================================================
# 5. COLUMN PROFILE SCHEMA
# ============================================================

class ColumnProfileSchema(BaseModel):
    """Profile information for one dataset column."""

    model_config = ConfigDict(extra="forbid")

    column_name: str
    data_type: str
    business_role: str | None = None

    missing_count: int = Field(ge=0)
    missing_percentage: float = Field(ge=0, le=100)
    unique_count: int = Field(ge=0)

    # Numeric or datetime statistics.
    statistics: (
        NumericStatisticsSchema
        | DatetimeStatisticsSchema
        | None
    ) = None

    # Boolean value counts.
    value_counts: list[ValueCountSchema] | None = None

    # Top values from text columns.
    top_values: list[ValueCountSchema] | None = None

    # Detailed categorical analysis.
    categorical_analysis: CategoricalAnalysisSchema | None = None


# ============================================================
# 6. COMPLETE DATASET PROFILE SCHEMA
# ============================================================

class DatasetProfileSchema(BaseModel):
    """Complete profile of an uploaded dataset."""

    model_config = ConfigDict(extra="forbid")

    row_count: int = Field(ge=0)
    column_count: int = Field(ge=0)
    duplicate_row_count: int = Field(ge=0)

    columns: list[ColumnProfileSchema]
