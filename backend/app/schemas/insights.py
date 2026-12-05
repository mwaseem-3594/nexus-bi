
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class BusinessInsightSchema(BaseModel):
    """One rule-based business insight."""

    model_config = ConfigDict(extra="forbid")

    type: Literal[
        "top_product",
        "top_category",
        "top_region",
        "return_rate",
        "discount_rate",
    ]

    title: str
    message: str
    value: float

    # Supporting data used to verify the insight.
    evidence: dict[str, Any] | None = None

    # Suggested business action based on the insight.
    recommendation: str | None = None
