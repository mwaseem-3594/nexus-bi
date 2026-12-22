from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors

from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle,
)
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)

from backend.app.schemas.reports import BusinessPerformanceReportSchema


NAVY = colors.HexColor("#14243A")
BLUE = colors.HexColor("#2563EB")
LIGHT_BLUE = colors.HexColor("#EFF6FF")
LIGHT_GREY = colors.HexColor("#F1F5F9")
DARK_GREY = colors.HexColor("#475569")
BORDER = colors.HexColor("#D9E2EC")
WHITE = colors.white


def _safe_text(value) -> str:
    """Escape text before placing it inside a ReportLab Paragraph."""
    if value is None:
        return "N/A"

    return escape(str(value))


def _money(value, currency: str) -> str:
    if value is None:
        return "N/A"

    return f"{currency} {value:,.2f}"


def _number(value, decimals=2) -> str:
    if value is None:
        return "N/A"

    return f"{value:,.{decimals}f}"


def _percentage(value) -> str:
    if value is None:
        return "N/A"

    rounded_value = Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    return f"{rounded_value:,.2f}%"

def _build_styles():
    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=27,
            textColor=NAVY,
            alignment=TA_LEFT,
            spaceAfter=5,
        )
    )

    styles.add(
        ParagraphStyle(
            name="SectionHeading",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=16,
            textColor=NAVY,
            spaceBefore=12,
            spaceAfter=7,
        )
    )

    styles.add(
        ParagraphStyle(
            name="BodySmall",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=DARK_GREY,
        )
    )

    styles.add(
        ParagraphStyle(
            name="TableHeader",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=7,
            leading=9,
            textColor=WHITE,
        )
    )

    styles.add(
        ParagraphStyle(
            name="TableCell",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=7,
            leading=9,
            textColor=NAVY,
        )
    )

    styles.add(
        ParagraphStyle(
            name="InsightTitle",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=11,
            textColor=NAVY,
        )
    )

    return styles


def _paragraph(value, style):
    return Paragraph(_safe_text(value), style)


def _make_table(data, widths, styles, repeat_rows=1):
    table = Table(
        data,
        colWidths=widths,
        repeatRows=repeat_rows,
        hAlign="LEFT",
    )

    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
                ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_GREY]),
            ]
        )
    )

    return table


def _section(title, styles):
    return Paragraph(title, styles["SectionHeading"])


def _key_value_table(rows, styles, page_width):
    data = []

    for label, value in rows:
        data.append(
            [
                _paragraph(label, styles["TableCell"]),
                _paragraph(value, styles["TableCell"]),
            ]
        )

    table = Table(
        data,
        colWidths=[page_width * 0.42, page_width * 0.58],
    )

    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_BLUE),
                ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    return table


def _profitability_table(items, name_field, currency, styles, page_width):
    headers = [
        "Name",
        "Sales lines",
        "Return lines",
        "Qty sold",
        "Net revenue",
        "Net COGS",
        "Gross profit",
        "Margin",
    ]

    data = [
        [_paragraph(header, styles["TableHeader"]) for header in headers]
    ]

    for item in items:
        name = getattr(item, name_field)

        data.append(
            [
                _paragraph(name, styles["TableCell"]),
                _paragraph(_number(item.sales_line_count, 0), styles["TableCell"]),
                _paragraph(_number(item.return_line_count, 0), styles["TableCell"]),
                _paragraph(_number(item.quantity_sold), styles["TableCell"]),
                _paragraph(_money(item.net_revenue, currency), styles["TableCell"]),
                _paragraph(_money(item.net_cogs, currency), styles["TableCell"]),
                _paragraph(_money(item.gross_profit, currency), styles["TableCell"]),
                _paragraph(_percentage(item.gross_profit_margin_percentage), styles["TableCell"]),
            ]
        )

    if len(data) == 1:
        data.append(
            [
                _paragraph("No records available.", styles["TableCell"]),
                "",
                "",
                "",
                "",
                "",
                "",
                "",
            ]
        )

    widths = [
        page_width * 0.20,
        page_width * 0.09,
        page_width * 0.09,
        page_width * 0.09,
        page_width * 0.14,
        page_width * 0.13,
        page_width * 0.14,
        page_width * 0.12,
    ]

    return _make_table(data, widths, styles)


def _draw_page(canvas, document):
    canvas.saveState()

    page_width, page_height = landscape(A4)

    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(
        document.leftMargin,
        13 * mm,
        page_width - document.rightMargin,
        13 * mm,
    )

    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(DARK_GREY)

    canvas.drawString(
        document.leftMargin,
        8 * mm,
        "Nexus BI | Business Performance Report",
    )

    canvas.drawRightString(
        page_width - document.rightMargin,
        8 * mm,
        f"Page {document.page}",
    )

    canvas.restoreState()


def generate_business_performance_pdf(
    report: BusinessPerformanceReportSchema,
) -> bytes:
    """Create a PDF from an already-validated business performance report."""

    if report.status != "success":
        raise ValueError("Only successful reports can be exported.")

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=14 * mm,
        leftMargin=14 * mm,
        topMargin=15 * mm,
        bottomMargin=19 * mm,
        title=report.report_title,
        author="Nexus BI",
        subject="Business Performance Report",
    )

    styles = _build_styles()
    page_width = landscape(A4)[0] - document.leftMargin - document.rightMargin

    story = []

    # --------------------------------------------------
    # REPORT HEADER
    # --------------------------------------------------

    story.append(
        Paragraph(
            _safe_text(report.report_title),
            styles["ReportTitle"],
        )
    )

    story.append(
        Paragraph(
            f"Source file: {_safe_text(report.source_filename)}",
            styles["BodySmall"],
        )
    )

    story.append(
        Paragraph(
            f"Generated: {_safe_text(report.generated_at.strftime('%d %b %Y, %H:%M UTC'))}",
            styles["BodySmall"],
        )
    )

    story.append(Spacer(1, 10))

    # --------------------------------------------------
    # EXECUTIVE SUMMARY
    # --------------------------------------------------

    story.append(_section("Executive Summary", styles))

    summary = report.executive_summary

    story.append(
        Paragraph(
            _safe_text(summary.summary),
            styles["BodySmall"],
        )
    )

    story.append(Spacer(1, 7))

    story.append(
        _key_value_table(
            [
                ("Total orders", _number(summary.total_orders, 0)),
                ("Net revenue", _money(summary.net_revenue, report.revenue_profit_performance.currency)),
                ("Gross profit", _money(summary.gross_profit, report.revenue_profit_performance.currency)),
                ("Profit margin", _percentage(summary.profit_margin_percentage)),
                ("Average order value", _money(summary.average_order_value, report.revenue_profit_performance.currency)),
            ],
            styles,
            page_width,
        )
    )

    # --------------------------------------------------
    # REVENUE AND PROFIT PERFORMANCE
    # --------------------------------------------------

    performance = report.revenue_profit_performance
    currency = performance.currency

    story.append(_section("Revenue and Profit Performance", styles))

    story.append(
        _key_value_table(
            [
                ("Gross sales", _money(performance.sales_gross, currency)),
                ("Less: sales discounts", _money(performance.sales_discount, currency)),
                ("Sales revenue after discounts", _money(performance.sales_revenue, currency)),
                ("Gross returns", _money(performance.gross_returns, currency)),
                ("Less: return discounts", _money(performance.return_discount, currency)),
                ("Net returns", _money(performance.net_returns, currency)),
                ("Net revenue", _money(performance.net_revenue, currency)),
                ("Net cost of goods sold", _money(performance.net_cogs, currency)),
                ("Gross profit", _money(performance.gross_profit, currency)),
                ("Profit margin", _percentage(performance.profit_margin_percentage)),
                ("Return rate", _percentage(performance.return_rate_percentage)),
                ("Discount rate", _percentage(performance.discount_rate_percentage)),
            ],
            styles,
            page_width,
        )
    )

    # --------------------------------------------------
    # SALES AND ORDER METRICS
    # --------------------------------------------------

    sales = report.sales_order_metrics

    story.append(_section("Sales and Order Metrics", styles))

    story.append(
        _key_value_table(
            [
                ("Transaction lines", _number(sales.transaction_line_count, 0)),
                ("Sales lines", _number(sales.sales_line_count, 0)),
                ("Return lines", _number(sales.return_line_count, 0)),
                ("Total orders", _number(sales.total_orders, 0)),
                ("Quantity sold", _number(sales.quantity_sold)),
                ("Quantity returned", _number(sales.quantity_returned)),
                ("Net quantity sold", _number(sales.net_quantity_sold)),
                ("Average order value", _money(sales.average_order_value, currency)),
            ],
            styles,
            page_width,
        )
    )

    # --------------------------------------------------
    # PRODUCT PROFITABILITY
    # --------------------------------------------------

    story.append(_section("Product Profitability", styles))

    story.append(
        _profitability_table(
            report.product_profitability,
            "product_name",
            currency,
            styles,
            page_width,
        )
    )

    # --------------------------------------------------
    # CATEGORY PROFITABILITY
    # --------------------------------------------------

    story.append(_section("Category Profitability", styles))

    story.append(
        _profitability_table(
            report.category_profitability,
            "category",
            currency,
            styles,
            page_width,
        )
    )

    # --------------------------------------------------
    # BUSINESS INSIGHTS
    # --------------------------------------------------

    story.append(_section("Business Insights and Recommendations", styles))

    if not report.business_insights:
        story.append(
            Paragraph(
                "No business insights are available for this analysis.",
                styles["BodySmall"],
            )
        )
    else:
        for index, insight in enumerate(report.business_insights, start=1):
            story.append(
                Paragraph(
                    f"{index}. {_safe_text(insight.title)}",
                    styles["InsightTitle"],
                )
            )

            story.append(
                Paragraph(
                    _safe_text(insight.message),
                    styles["BodySmall"],
                )
            )

            story.append(
                Paragraph(
                    f"Value: {_safe_text(insight.value)}",
                    styles["BodySmall"],
                )
            )

            if insight.recommendation:
                story.append(
                    Paragraph(
                        f"Recommendation: {_safe_text(insight.recommendation)}",
                        styles["BodySmall"],
                    )
                )

            story.append(Spacer(1, 6))

    # --------------------------------------------------
    # DATA QUALITY
    # --------------------------------------------------

    quality = report.data_quality

    story.append(_section("Data Quality Summary", styles))

    story.append(
        _key_value_table(
            [
                ("Quality status", quality.status.upper()),
                ("Rows", _number(quality.row_count, 0)),
                ("Columns", _number(quality.column_count, 0)),
                ("Missing values", _number(quality.missing_value_count, 0)),
                ("Duplicate rows", _number(quality.duplicate_row_count, 0)),
                ("Quality issues", _number(len(quality.issues), 0)),
            ],
            styles,
            page_width,
        )
    )

    if quality.issues:
        story.append(Spacer(1, 8))
        story.append(_section("Data Quality Issues", styles))

        issue_headers = [
            "Severity",
            "Code",
            "Description",
            "Count",
            "Column",
        ]

        issue_data = [
            [
                _paragraph(value, styles["TableHeader"])
                for value in issue_headers
            ]
        ]

        for issue in quality.issues:
            issue_data.append(
                [
                    _paragraph(issue.severity.upper(), styles["TableCell"]),
                    _paragraph(issue.code, styles["TableCell"]),
                    _paragraph(issue.message, styles["TableCell"]),
                    _paragraph(_number(issue.count, 0), styles["TableCell"]),
                    _paragraph(issue.column_name or "N/A", styles["TableCell"]),
                ]
            )

        issue_widths = [
            page_width * 0.12,
            page_width * 0.16,
            page_width * 0.42,
            page_width * 0.10,
            page_width * 0.20,
        ]

        story.append(
            _make_table(
                issue_data,
                issue_widths,
                styles,
            )
        )

    document.build(
        story,
        onFirstPage=_draw_page,
        onLaterPages=_draw_page,
    )

    return buffer.getvalue()