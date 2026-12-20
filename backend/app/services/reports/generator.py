
from datetime import datetime, timezone

from backend.app.schemas.analysis import DatasetAnalysisResponse
from backend.app.schemas.reports import (
    BusinessPerformanceReportSchema,
    ExecutiveSummarySchema,
    RevenueProfitPerformanceSchema,
    SalesOrderMetricsSchema,
    ReportDataQualitySchema,
    ReportQualityIssueSchema,
)


def generate_business_performance_report(
    analysis_data: dict,
    analysis_id: str,
    dataset_id: str | None,
    source_filename: str,
) -> BusinessPerformanceReportSchema:

    analysis = DatasetAnalysisResponse.model_validate(analysis_data)

    if analysis.status != "success":
        raise ValueError("Cannot generate a report from a failed analysis.")

    if analysis.metrics is None:
        raise ValueError(
            "Business performance reports are only available for retail-compatible analyses."
        )

    metrics = analysis.metrics
    quality = analysis.data_quality

    summary = (
        f"The dataset contains {metrics.total_orders:,} orders, "
        f"with net revenue of {metrics.currency} {metrics.net_revenue:,.2f} "
        f"and gross profit of {metrics.currency} {metrics.gross_profit:,.2f}."
    )

    executive_summary = ExecutiveSummarySchema(
        summary=summary,
        total_orders=metrics.total_orders,
        net_revenue=metrics.net_revenue,
        gross_profit=metrics.gross_profit,
        profit_margin_percentage=metrics.profit_margin_percentage,
        average_order_value=metrics.average_order_value,
    )

    revenue_performance = RevenueProfitPerformanceSchema(
        currency=metrics.currency,
        sales_gross=metrics.sales_gross,
        sales_revenue=metrics.sales_revenue,
        sales_discount=metrics.sales_discount,
        net_revenue=metrics.net_revenue,
        gross_returns=metrics.gross_returns,
        return_discount=metrics.return_discount,
        net_returns=metrics.net_returns,
        net_cogs=metrics.net_cogs,
        gross_profit=metrics.gross_profit,
        profit_margin_percentage=metrics.profit_margin_percentage,
        return_rate_percentage=metrics.return_rate_percentage,
        discount_rate_percentage=metrics.discount_rate_percentage,
    )

    sales_metrics = SalesOrderMetricsSchema(
        transaction_line_count=metrics.transaction_line_count,
        sales_line_count=metrics.sales_line_count,
        return_line_count=metrics.return_line_count,
        total_orders=metrics.total_orders,
        quantity_sold=metrics.quantity_sold,
        quantity_returned=metrics.quantity_returned,
        net_quantity_sold=metrics.net_quantity_sold,
        average_order_value=metrics.average_order_value,
    )

    quality_summary = ReportDataQualitySchema(
        status=quality.status,
        row_count=quality.row_count,
        column_count=quality.column_count,
        missing_value_count=quality.missing_value_count,
        duplicate_row_count=quality.duplicate_row_count,
        issues=[
            ReportQualityIssueSchema(
                severity=issue.severity,
                code=issue.code,
                message=issue.message,
                count=issue.count,
                column_name=issue.column_name,
            )
            for issue in quality.issues
        ],
    )

    return BusinessPerformanceReportSchema(
        status="success",
        report_type="business_performance",
        report_title="Business Performance Report",
        analysis_id=analysis_id,
        dataset_id=dataset_id,
        source_filename=source_filename,
        generated_at=datetime.now(timezone.utc),
        executive_summary=executive_summary,
        revenue_profit_performance=revenue_performance,
        sales_order_metrics=sales_metrics,
        product_profitability=analysis.product_profitability or [],
        category_profitability=analysis.category_profitability or [],
        business_insights=analysis.insights or [],
        data_quality=quality_summary,
    )
