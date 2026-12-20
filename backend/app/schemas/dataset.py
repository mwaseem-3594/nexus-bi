
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.common import APIResponse


# --------------------------------------------------
# DATASET UPLOAD
# --------------------------------------------------

class DatasetUploadData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    filename: str
    stored_filename: str
    file_size_bytes: int = Field(ge=0)
    row_count: int = Field(ge=0)
    column_count: int = Field(ge=0)
    columns: list[str]


class DatasetUploadResponse(APIResponse[DatasetUploadData]):
    pass


# --------------------------------------------------
# DATASET LIST
# --------------------------------------------------

class DatasetListItemSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    filename: str
    file_type: Literal["csv", "xlsx"]
    file_size_bytes: int = Field(ge=0)
    row_count: int | None = Field(default=None, ge=0)
    column_count: int | None = Field(default=None, ge=0)
    uploaded_at: datetime | None = None


class DatasetListData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_datasets: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total_pages: int = Field(ge=0)
    datasets: list[DatasetListItemSchema]


class DatasetListResponse(APIResponse[DatasetListData]):
    pass


# --------------------------------------------------
# DATASET DETAILS
# --------------------------------------------------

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


class DatasetDetailData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset: DatasetDetailSchema


class DatasetDetailResponse(APIResponse[DatasetDetailData]):
    pass


# --------------------------------------------------
# DATASET DELETE
# --------------------------------------------------

class DatasetDeleteData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: str
    file_deleted: bool
    database_record_deleted: bool


class DatasetDeleteResponse(APIResponse[DatasetDeleteData]):
    pass
