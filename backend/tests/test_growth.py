
from copy import deepcopy

import pandas as pd
import pytest

from backend.app.services.growth.analyzer import calculate_sales_growth


def make_transactions(rows):
    """
    Create a DataFrame using the columns required by
    the Sales Growth Analytics service.
    """

    return pd.DataFrame(
        rows,
        columns=[
            "Transaction_Date",
            "Transaction_Type",
            "Quantity",
            "Unit_Price",
            "Discount_Amount",
        ],
    )


def test_calculates_daily_revenue_for_sales_and_returns():
    dataframe = make_transactions([
        ("2025-01-01", "Sale", 2, 100, 10),
        ("2025-01-01", "Return", 1, 100, 0),
        ("2025-01-02", "Sale", 1, 200, 20),
    ])

    result = calculate_sales_growth(dataframe)

    assert result["daily_revenue"] == [
        {
            "date": pd.Timestamp("2025-01-01").date(),
            "net_revenue": 90.00,
        },
        {
            "date": pd.Timestamp("2025-01-02").date(),
            "net_revenue": 180.00,
        },
    ]


def test_limits_daily_history_but_preserves_full_monthly_history():
    dataframe = make_transactions([
        ("2000-01-10", "Sale", 10, 100, 0),
        ("2015-12-23", "Sale", 1, 50, 0),
        ("2015-12-24", "Sale", 1, 100, 0),
        ("2025-12-24", "Sale", 1, 200, 0),
    ])

    result = calculate_sales_growth(dataframe)

    daily = result["daily_revenue"]
    monthly = result["monthly_revenue"]

    # The ten-calendar-year cutoff is inclusive.
    assert daily[0]["date"] == pd.Timestamp("2015-12-24").date()
    assert daily[0]["net_revenue"] == 100.00
    assert daily[-1]["date"] == pd.Timestamp("2025-12-24").date()

    # The older transaction is excluded from daily history,
    # but retained in monthly history and best-month calculations.
    assert monthly[0]["month"] == pd.Timestamp("2000-01-01").date()
    assert monthly[0]["net_revenue"] == 1000.00
    assert monthly[-1]["month"] == pd.Timestamp("2025-12-01").date()
    assert len(monthly) == 312

    assert result["best_performing_month"] == {
        "month": pd.Timestamp("2000-01-01").date(),
        "net_revenue": 1000.00,
    }


def test_daily_reporting_cutoff_handles_leap_day():
    dataframe = make_transactions([
        ("2010-01-01", "Sale", 1, 100, 0),
        ("2024-02-29", "Sale", 1, 200, 0),
    ])

    result = calculate_sales_growth(dataframe)

    # February 29 minus ten calendar years becomes February 28.
    assert result["daily_revenue"][0]["date"] == (
        pd.Timestamp("2014-02-28").date()
    )

    assert result["daily_revenue"][-1]["date"] == (
        pd.Timestamp("2024-02-29").date()
    )

    # Monthly history still starts with the original transaction.
    assert result["monthly_revenue"][0]["month"] == (
        pd.Timestamp("2010-01-01").date()
    )


def test_calculates_monthly_revenue_and_growth():
    dataframe = make_transactions([
        ("2025-01-10", "Sale", 2, 100, 0),
        ("2025-02-10", "Sale", 3, 100, 0),
    ])

    result = calculate_sales_growth(dataframe)

    january = result["monthly_revenue"][0]
    february = result["monthly_revenue"][1]

    assert january["net_revenue"] == 200.00
    assert january["previous_month_revenue"] is None
    assert january["revenue_change"] is None
    assert january["growth_percentage"] is None

    assert february["net_revenue"] == 300.00
    assert february["previous_month_revenue"] == 200.00
    assert february["revenue_change"] == 100.00
    assert february["growth_percentage"] == 50.00


def test_fills_missing_days_with_zero_revenue():
    dataframe = make_transactions([
        ("2025-01-01", "Sale", 1, 100, 0),
        ("2025-01-03", "Sale", 1, 200, 0),
    ])

    result = calculate_sales_growth(dataframe)

    daily_revenue = result["daily_revenue"]

    assert len(daily_revenue) == 3
    assert daily_revenue[0]["net_revenue"] == 100.00
    assert daily_revenue[1]["net_revenue"] == 0.00
    assert daily_revenue[2]["net_revenue"] == 200.00


def test_fills_missing_months_with_zero_revenue():
    dataframe = make_transactions([
        ("2025-01-10", "Sale", 1, 100, 0),
        ("2025-03-10", "Sale", 1, 300, 0),
    ])

    result = calculate_sales_growth(dataframe)

    monthly_revenue = result["monthly_revenue"]

    assert len(monthly_revenue) == 3

    assert monthly_revenue[0]["net_revenue"] == 100.00
    assert monthly_revenue[1]["net_revenue"] == 0.00
    assert monthly_revenue[2]["net_revenue"] == 300.00

    assert monthly_revenue[2]["previous_month_revenue"] == 0.00
    assert monthly_revenue[2]["growth_percentage"] is None


def test_growth_percentage_is_none_when_previous_revenue_is_zero():
    dataframe = make_transactions([
        ("2025-01-10", "Sale", 1, 100, 0),
        ("2025-02-10", "Return", 1, 100, 0),
        ("2025-03-10", "Sale", 2, 100, 0),
    ])

    result = calculate_sales_growth(dataframe)

    february = result["monthly_revenue"][1]
    march = result["monthly_revenue"][2]

    assert february["net_revenue"] == -100.00
    assert march["previous_month_revenue"] == -100.00
    assert march["growth_percentage"] is None


def test_identifies_best_performing_month():
    dataframe = make_transactions([
        ("2025-01-10", "Sale", 1, 100, 0),
        ("2025-02-10", "Sale", 3, 100, 0),
        ("2025-03-10", "Sale", 2, 100, 0),
    ])

    result = calculate_sales_growth(dataframe)

    assert result["best_performing_month"] == {
        "month": pd.Timestamp("2025-02-01").date(),
        "net_revenue": 300.00,
    }


def test_best_month_uses_original_decimal_precision():
    """
    Both monthly amounts round to PKR 100.00.

    February is actually larger before rounding, so it
    must be selected as the best-performing month.
    """

    dataframe = make_transactions([
        ("2025-01-10", "Sale", 1, 100.003, 0),
        ("2025-02-10", "Sale", 1, 100.004, 0),
    ])

    result = calculate_sales_growth(dataframe)

    assert result["best_performing_month"]["month"] == (
        pd.Timestamp("2025-02-01").date()
    )

    assert result["best_performing_month"]["net_revenue"] == 100.00


def test_rejects_missing_transaction_dates():
    dataframe = make_transactions([
        (None, "Sale", 1, 100, 0),
    ])

    with pytest.raises((ValueError, TypeError)):
        calculate_sales_growth(dataframe)


def test_rejects_invalid_transaction_dates():
    dataframe = make_transactions([
        ("not-a-date", "Sale", 1, 100, 0),
    ])

    with pytest.raises((ValueError, TypeError)):
        calculate_sales_growth(dataframe)


def test_rejects_unsupported_transaction_type():
    dataframe = make_transactions([
        ("2025-01-01", "Refund", 1, 100, 0),
    ])

    with pytest.raises(ValueError):
        calculate_sales_growth(dataframe)


@pytest.mark.parametrize(
    "quantity, unit_price, discount",
    [
        (0, 100, 0),
        (-1, 100, 0),
        (1, -100, 0),
        (1, 100, -1),
        (1, 100, 101),
    ],
)
def test_rejects_invalid_transaction_values(
    quantity,
    unit_price,
    discount,
):
    dataframe = make_transactions([
        (
            "2025-01-01",
            "Sale",
            quantity,
            unit_price,
            discount,
        ),
    ])

    with pytest.raises((ValueError, TypeError)):
        calculate_sales_growth(dataframe)


@pytest.mark.parametrize(
    "invalid_value",
    [
        "invalid",
        float("inf"),
        float("-inf"),
    ],
)
def test_rejects_invalid_numeric_values(invalid_value):
    dataframe = make_transactions([
        ("2025-01-01", "Sale", 1, invalid_value, 0),
    ])

    with pytest.raises((ValueError, TypeError)):
        calculate_sales_growth(dataframe)


def test_rejects_missing_required_columns():
    dataframe = pd.DataFrame({
        "Transaction_Date": ["2025-01-01"],
        "Transaction_Type": ["Sale"],
        "Quantity": [1],
    })

    with pytest.raises(ValueError):
        calculate_sales_growth(dataframe)


def test_rejects_duplicate_columns():
    dataframe = pd.DataFrame(
        [
            ["2025-01-01", "Sale", 1, 100, 0, 100],
        ],
        columns=[
            "Transaction_Date",
            "Transaction_Type",
            "Quantity",
            "Unit_Price",
            "Discount_Amount",
            "Unit_Price",
        ],
    )

    with pytest.raises(ValueError):
        calculate_sales_growth(dataframe)


def test_rejects_empty_dataframe():
    dataframe = make_transactions([])

    with pytest.raises(ValueError):
        calculate_sales_growth(dataframe)


def test_rejects_non_dataframe_input():
    with pytest.raises((ValueError, TypeError)):
        calculate_sales_growth([])


def test_does_not_modify_original_dataframe():
    dataframe = make_transactions([
        ("2025-01-01", "Sale", 2, 100, 10),
        ("2025-01-02", "Sale", 1, 200, 0),
    ])

    original_dataframe = deepcopy(dataframe)

    calculate_sales_growth(dataframe)

    pd.testing.assert_frame_equal(
        dataframe,
        original_dataframe,
    )


def test_returns_pkr_currency():
    dataframe = make_transactions([
        ("2025-01-01", "Sale", 1, 100, 0),
    ])

    result = calculate_sales_growth(dataframe)

    assert result["currency"] == "PKR"


def test_rejects_unrepresentable_monetary_result():
    dataframe = make_transactions([
        ("2025-01-10", "Sale", 1, "1e30", 0),
    ])

    with pytest.raises(ValueError, match="monetary result"):
        calculate_sales_growth(dataframe)


def test_rejects_unrepresentable_growth_percentage():
    dataframe = make_transactions([
        ("2025-01-10", "Sale", 1, "1e-10", 0),
        ("2025-02-10", "Sale", 1, "1e20", 0),
    ])

    with pytest.raises(ValueError, match="growth percentage"):
        calculate_sales_growth(dataframe)
