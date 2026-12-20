
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from backend.app.schemas.insights import BusinessInsightSchema
from backend.app.schemas.product_profitability import ProductProfitabilitySchema
from backend.app.schemas.category_profitability import CategoryProfitabilitySchema


class ExecutiveSummarySchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str
    total_orders: int
    net_revenue: float
    gross_profit: float
    profit_margin_percentage: float | None
    average_order_value: float | None


class RevenueProfitPerformanceSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: str
    sales_gross: float
    sales_revenue: float
    sales_discount: float
    net_revenue: float
    gross_returns: float
    return_discount: float
    net_returns: float
    net_cogs: float
    gross_profit: float
    profit_margin_percentage: float | None
    return_rate_percentage: float | None
    discount_rate_percentage: float | None


class SalesOrderMetricsSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_line_count: int
    sales_line_count: int
    return_line_count: int
    total_orders: int
    quantity_sold: float
    quantity_returned: float
    net_quantity_sold: float
    average_order_value: float | None


class ReportQualityIssueSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    severity: Literal["error", "warning"]
    code: str
    message: str
    count: int
    column_name: str | None = None


class ReportDataQualitySchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["passed", "warning", "failed"]
    row_count: int
    column_count: int
    missing_value_count: int
    duplicate_row_count: int
    issues: list[ReportQualityIssueSchema]


class BusinessPerformanceReportSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["success"]
    report_type: Literal["business_performance"]
    report_title: str

    analysis_id: str
    dataset_id: str | None
    source_filename: str
    generated_at: datetime

    executive_summary: ExecutiveSummarySchema
    revenue_profit_performance: RevenueProfitPerformanceSchema
    sales_order_metrics: SalesOrderMetricsSchema

    product_profitability: list[ProductProfitabilitySchema]
    category_profitability: list[CategoryProfitabilitySchema]
    business_insights: list[BusinessInsightSchema]

    data_quality: ReportDataQualitySchema
