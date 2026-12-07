
"""Nexus BI business metrics package."""

from .calculator import (
    calculate_sales_metrics,
    calculate_product_profitability,
    calculate_category_profitability,
)

__all__ = [
    "calculate_sales_metrics",
    "calculate_product_profitability",
    "calculate_category_profitability",
]
