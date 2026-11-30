from typing import Literal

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
