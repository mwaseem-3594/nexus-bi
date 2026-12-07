
from pydantic import BaseModel, ConfigDict, Field


class CategoryProfitabilitySchema(BaseModel):
    """Financial profitability results for one product category."""

    model_config = ConfigDict(extra="forbid")

    category: str
    currency: str = "PKR"

    sales_line_count: int = Field(ge=0)
    return_line_count: int = Field(ge=0)

    quantity_sold: float = Field(ge=0)
    quantity_returned: float = Field(ge=0)

    sales_gross: float
    sales_discount: float
    sales_revenue: float

    gross_returns: float
    return_discount: float
    net_returns: float
    net_revenue: float

    sales_cogs: float
    restocked_return_cost: float
    net_cogs: float

    gross_profit: float
    gross_profit_margin_percentage: float | None = None
