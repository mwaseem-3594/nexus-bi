
"""Sales growth analytics for validated Nexus BI retail datasets."""

from __future__ import annotations

from datetime import date
from decimal import (
    Decimal,
    DecimalException,
    InvalidOperation,
    ROUND_HALF_UP,
)
import math

import pandas as pd


GROWTH_REQUIRED_COLUMNS = {
    "Transaction_Date",
    "Transaction_Type",
    "Quantity",
    "Unit_Price",
    "Discount_Amount",
}

CENT = Decimal("0.01")
ZERO = Decimal("0")

# Daily reporting is limited to the most recent ten calendar years.
# Monthly reporting and best-month calculations retain full history.
MAX_DAILY_REPORTING_YEARS = 10


def _to_decimal(value, column: str, row_number: int) -> Decimal:
    """Convert a value into a finite Decimal."""

    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(
            f"{column} contains an invalid number "
            f"at spreadsheet row {row_number}."
        ) from None

    if not number.is_finite():
        raise ValueError(
            f"{column} contains a non-finite number "
            f"at spreadsheet row {row_number}."
        )

    return number


def _safe_float(
    value: Decimal,
    result_type: str,
    places: Decimal | None = None,
) -> float:
    """Convert a Decimal result into a finite float safely."""

    try:
        rounded = (
            value.quantize(places, rounding=ROUND_HALF_UP)
            if places is not None
            else value
        )
        result = float(rounded)

    except (DecimalException, OverflowError, ValueError):
        raise ValueError(
            f"Calculated {result_type} exceeds the supported numeric range."
        ) from None

    if not rounded.is_finite() or not math.isfinite(result):
        raise ValueError(
            f"Calculated {result_type} exceeds the supported numeric range."
        )

    return result


def _money(value: Decimal) -> float:
    """Round a monetary result to two decimal places safely."""

    return _safe_float(value, "monetary result", CENT)


def _parse_transaction_dates(dataframe: pd.DataFrame) -> list[date]:
    """Parse transaction dates without modifying the input."""

    parsed_dates = []

    for row_number, value in enumerate(
        dataframe["Transaction_Date"],
        start=2,
    ):
        try:
            parsed = pd.Timestamp(value)
        except (ValueError, TypeError, OverflowError):
            parsed = pd.NaT

        if pd.isna(parsed):
            raise ValueError(
                "Transaction_Date contains a missing or invalid date "
                f"at spreadsheet row {row_number}."
            )

        parsed_dates.append(parsed.date())

    return parsed_dates


def _daily_reporting_start(
    first_date: date,
    last_date: date,
) -> date:
    """Return the first date included in the daily reporting window."""

    cutoff_year = last_date.year - MAX_DAILY_REPORTING_YEARS

    if cutoff_year < 1:
        cutoff = date.min
    else:
        try:
            cutoff = last_date.replace(year=cutoff_year)
        except ValueError:
            # Handle February 29 when the cutoff year is not a leap year.
            cutoff = last_date.replace(
                year=cutoff_year,
                day=28,
            )

    return max(first_date, cutoff)


def calculate_sales_growth(dataframe: pd.DataFrame) -> dict:
    """
    Calculate daily and monthly net revenue and monthly growth.

    Revenue treatment matches calculate_sales_metrics():

        Net Revenue = Sales Revenue - Net Returns

    Sale contribution:
        (Quantity * Unit_Price) - Discount_Amount

    Return contribution:
        -((Quantity * Unit_Price) - Discount_Amount)

    Each return affects the date on which the return was recorded.

    Daily history covers at most the most recent ten calendar years.
    Monthly history and best-performing-month calculations retain the
    complete transaction history. Missing calendar days and months
    are included with zero revenue.
    A growth percentage is None when the previous month's revenue
    is zero or negative because that percentage would be misleading.

    The input DataFrame is never modified.
    """

    # STEP 1: CHECK INPUT
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")

    if dataframe.columns.has_duplicates:
        raise ValueError("Dataset contains duplicate column names.")

    missing_columns = sorted(
        GROWTH_REQUIRED_COLUMNS - set(dataframe.columns)
    )

    if missing_columns:
        raise ValueError(
            f"Missing required growth columns: {missing_columns}"
        )

    if dataframe.empty:
        raise ValueError(
            "Cannot calculate sales growth from an empty dataset."
        )

    # STEP 2: VALIDATE TRANSACTION TYPES
    transaction_types = dataframe["Transaction_Type"]

    if transaction_types.isna().any():
        raise ValueError("Transaction_Type contains missing values.")

    allowed_types = {"Sale", "Return"}

    invalid_types = set(transaction_types.unique()) - allowed_types

    if invalid_types:
        raise ValueError(
            "Transaction_Type must contain only 'Sale' and 'Return'."
        )

    # STEP 3: PARSE DATES
    transaction_dates = _parse_transaction_dates(dataframe)

    # STEP 4: CALCULATE NET REVENUE CONTRIBUTION BY DATE
    daily_totals: dict[date, Decimal] = {}

    selected_columns = [
        "Transaction_Type",
        "Quantity",
        "Unit_Price",
        "Discount_Amount",
    ]

    rows = dataframe.loc[:, selected_columns].itertuples(
        index=False,
        name=None,
    )

    for row_number, row in enumerate(rows, start=2):
        (
            transaction_type,
            raw_quantity,
            raw_unit_price,
            raw_discount,
        ) = row

        quantity = _to_decimal(
            raw_quantity,
            "Quantity",
            row_number,
        )

        unit_price = _to_decimal(
            raw_unit_price,
            "Unit_Price",
            row_number,
        )

        discount = _to_decimal(
            raw_discount,
            "Discount_Amount",
            row_number,
        )

        if quantity <= ZERO:
            raise ValueError(
                f"Quantity must be positive at spreadsheet row {row_number}."
            )

        if unit_price < ZERO:
            raise ValueError(
                f"Unit_Price cannot be negative at spreadsheet row {row_number}."
            )

        line_gross = quantity * unit_price

        if discount < ZERO or discount > line_gross:
            raise ValueError(
                "Discount_Amount is outside the allowed range "
                f"at spreadsheet row {row_number}."
            )

        line_revenue = line_gross - discount

        if transaction_type == "Return":
            line_revenue = -line_revenue

        transaction_date = transaction_dates[row_number - 2]

        daily_totals[transaction_date] = (
            daily_totals.get(transaction_date, ZERO)
            + line_revenue
        )

    # STEP 5: BUILD A CONTINUOUS DAILY SERIES
    first_date = min(transaction_dates)
    last_date = max(transaction_dates)

    daily_start = _daily_reporting_start(
        first_date,
        last_date,
    )

    daily_points = []

    for timestamp in pd.date_range(
        start=daily_start,
        end=last_date,
        freq="D",
    ):
        current_date = timestamp.date()

        revenue = daily_totals.get(current_date, ZERO)

        daily_points.append({
            "date": current_date,
            "net_revenue": _money(revenue),
        })

    # STEP 6: AGGREGATE REVENUE BY CALENDAR MONTH
    monthly_totals: dict[tuple[int, int], Decimal] = {}

    for transaction_date, revenue in daily_totals.items():
        month_key = (
            transaction_date.year,
            transaction_date.month,
        )

        monthly_totals[month_key] = (
            monthly_totals.get(month_key, ZERO)
            + revenue
        )

    # STEP 7: BUILD CONTINUOUS MONTHLY SERIES
    first_month = pd.Timestamp(first_date).to_period("M")
    last_month = pd.Timestamp(last_date).to_period("M")

    month_range = pd.period_range(
        start=first_month,
        end=last_month,
        freq="M",
    )

    monthly_points = []
    previous_revenue: Decimal | None = None

    for month_period in month_range:
        month_key = (
            month_period.year,
            month_period.month,
        )

        current_revenue = monthly_totals.get(
            month_key,
            ZERO,
        )

        month_start = month_period.to_timestamp().date()

        if previous_revenue is None:
            previous_month_revenue = None
            revenue_change = None
            growth_percentage = None

        else:
            previous_month_revenue = previous_revenue

            revenue_change = (
                current_revenue - previous_revenue
            )

            if previous_revenue > ZERO:
                try:
                    growth_percentage = (
                        revenue_change
                        / previous_revenue
                        * Decimal("100")
                    )
                except DecimalException:
                    raise ValueError(
                        "Calculated growth percentage exceeds the "
                        "supported numeric range."
                    ) from None

                growth_percentage = _safe_float(
                    growth_percentage,
                    "growth percentage",
                    Decimal("0.0001"),
                )

            else:
                growth_percentage = None

        monthly_points.append({
            "month": month_start,
            "net_revenue": _money(current_revenue),
            "previous_month_revenue": (
                _money(previous_month_revenue)
                if previous_month_revenue is not None
                else None
            ),
            "revenue_change": (
                _money(revenue_change)
                if revenue_change is not None
                else None
            ),
            "growth_percentage": growth_percentage,
        })

        previous_revenue = current_revenue

    # STEP 8: IDENTIFY THE BEST-PERFORMING MONTH
    # Compare original Decimal values, not rounded API values.

    best_month_period = max(
        month_range,
        key=lambda period: monthly_totals.get(
            (period.year, period.month),
            ZERO,
        ),
    )

    best_month_revenue = monthly_totals.get(
        (
            best_month_period.year,
            best_month_period.month,
        ),
        ZERO,
    )

    best_performing_month = {
        "month": best_month_period.to_timestamp().date(),
        "net_revenue": _money(best_month_revenue),
    }

    # STEP 9: RETURN RESULTS
    return {
        "currency": "PKR",
        "daily_revenue": daily_points,
        "monthly_revenue": monthly_points,
        "best_performing_month": best_performing_month,
    }
