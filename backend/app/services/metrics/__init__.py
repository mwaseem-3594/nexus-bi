
"""Nexus BI business metrics package."""

from .calculator import (
    calculate_product_profitability,
    calculate_sales_metrics,
)

__all__ = [
    "calculate_sales_metrics",
    "calculate_product_profitability",
]
