
from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class DailyRevenuePointSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date: date
    net_revenue: float


class MonthlyRevenuePointSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    month: date
    net_revenue: float

    previous_month_revenue: float | None = None
    revenue_change: float | None = None
    growth_percentage: float | None = Field(
        default=None,
        description="Month-over-month percentage change. None when the previous month has no positive revenue.",
    )


class BestPerformingMonthSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    month: date
    net_revenue: float


class SalesGrowthAnalyticsSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: str = "PKR"

    daily_revenue: list[DailyRevenuePointSchema]

    monthly_revenue: list[MonthlyRevenuePointSchema]

    best_performing_month: BestPerformingMonthSchema | None = None
