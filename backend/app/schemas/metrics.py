
from pydantic import BaseModel, ConfigDict, Field


class SalesMetricsSchema(BaseModel):
    """Financial and operational KPIs returned by Nexus BI."""

    model_config = ConfigDict(extra="forbid")

    currency: str = "PKR"

    transaction_line_count: int = Field(ge=0)
    sales_line_count: int = Field(ge=0)
    return_line_count: int = Field(ge=0)
    total_orders: int = Field(ge=0)

    # Quantity KPIs
    quantity_sold: float = Field(ge=0)
    quantity_returned: float = Field(ge=0)
    net_quantity_sold: float

    # Revenue KPIs
    sales_gross: float
    sales_discount: float
    sales_revenue: float

    gross_returns: float
    return_discount: float
    net_returns: float
    net_revenue: float

    # Cost and profitability KPIs
    sales_cogs: float
    restocked_return_cost: float
    net_cogs: float
    gross_profit: float

    # Performance percentages
    profit_margin_percentage: float | None = None
    return_rate_percentage: float | None = None
    discount_rate_percentage: float | None = None

    # Order KPIs
    average_order_value: float | None = None
