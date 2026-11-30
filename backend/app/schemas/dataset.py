from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DatasetUploadResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["success"]
    message: str
    dataset_id: str
    filename: str
    stored_filename: str
    file_size_bytes: int = Field(ge=0)
    row_count: int = Field(ge=0)
    column_count: int = Field(ge=0)
    columns: list[str]


class DatasetListItemSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    filename: str
    file_type: Literal["csv", "xlsx"]
    file_size_bytes: int = Field(ge=0)
    row_count: int | None = Field(default=None, ge=0)
    column_count: int | None = Field(default=None, ge=0)
    uploaded_at: datetime | None = None


class DatasetListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["success"]
    total_datasets: int = Field(ge=0)
    datasets: list[DatasetListItemSchema]


class DatasetDetailSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    filename: str
    stored_filename: str
    file_type: Literal["csv", "xlsx"]
    file_size_bytes: int = Field(ge=0)
    row_count: int | None = Field(default=None, ge=0)
    column_count: int | None = Field(default=None, ge=0)
    uploaded_at: datetime | None = None


class DatasetDetailResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["success"]
    dataset: DatasetDetailSchema


class DatasetDeleteResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["success"]
    message: str
    dataset_id: str
    file_deleted: bool
    database_record_deleted: bool
