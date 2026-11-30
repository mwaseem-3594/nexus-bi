
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict


# T represents the type of data returned by an API endpoint.
T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    """Standard success response for all Nexus BI endpoints."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["success"] = "success"
    message: str
    data: T


class APIErrorDetail(BaseModel):
    """Details about an API error."""

    model_config = ConfigDict(extra="forbid")

    code: str
    message: str


class APIErrorResponse(BaseModel):
    """Standard error response for Nexus BI endpoints."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["error"] = "error"
    error: APIErrorDetail
