
from pathlib import Path

import pandas as pd
import pytest

from backend.app.services.metrics import calculate_sales_metrics


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_FILE = (
    PROJECT_ROOT
    / "sample_data"
    / "nexus_bi_retail_test_foundation"
    / "retail_sales_clean.csv"
)


def load_clean_data():
    return pd.read_csv(DATA_FILE)


def make_test_transactions(
    return_restocked=True,
    return_cost_price=999,
    return_quantity=1,
):
    """
    Create a small sale and return dataset.

    Original sale:
        Quantity: 1
        Unit price: PKR 100
        Cost price: PKR 60

    Return:
        References the original sale.
        Its Cost_Price is deliberately different by default.
    """

    return pd.DataFrame({
        "Line_ID": [
            "SALE-001",
            "RETURN-001",
        ],
        "Original_Line_ID": [
            None,
            "SALE-001",
        ],
        "Order_ID": [
            "ORDER-001",
            "ORDER-001",
        ],
        "Transaction_Type": [
            "Sale",
            "Return",
        ],
        "Quantity": [
            1,
            return_quantity,
        ],
        "Unit_Price": [
            100,
            100,
        ],
        "Cost_Price": [
            60,
            return_cost_price,
        ],
        "Discount_Amount": [
            0,
            0,
        ],
        "Restocked": [
            None,
            return_restocked,
        ],
    })


# ============================================================
# 1. FINANCIAL METRICS TESTS
# ============================================================

def test_financial_metrics_match_reference():
    df = load_clean_data()

    metrics = calculate_sales_metrics(df)

    assert metrics["currency"] == "PKR"
    assert metrics["transaction_line_count"] == 5000
    assert metrics["sales_line_count"] == 4750
    assert metrics["return_line_count"] == 250
    assert metrics["total_orders"] == 2500

    assert metrics["net_revenue"] == pytest.approx(
        76338445.72, abs=0.01
    )

    assert metrics["gross_profit"] == pytest.approx(
        20986222.73, abs=0.01
    )

    assert metrics["profit_margin_percentage"] == pytest.approx(
        27.4910, abs=0.0001
    )


def test_empty_dataset_is_rejected():
    df = load_clean_data().iloc[0:0]

    with pytest.raises(ValueError, match="empty dataset"):
        calculate_sales_metrics(df)


def test_missing_column_is_rejected():
    df = load_clean_data().drop(columns=["Cost_Price"])

    with pytest.raises(ValueError, match="Missing required metric columns"):
        calculate_sales_metrics(df)


def test_invalid_return_restocked_value_is_rejected():
    df = load_clean_data()

    return_index = df.index[
        df["Transaction_Type"] == "Return"
    ][0]

    df["Restocked"] = df["Restocked"].astype(object)
    df.loc[return_index, "Restocked"] = "yes"

    with pytest.raises(ValueError, match="Boolean Restocked"):
        calculate_sales_metrics(df)


def test_sale_with_missing_or_blank_order_id_is_rejected():
    for invalid_order_id in (None, "   "):
        df = make_test_transactions()
        df.loc[0, "Order_ID"] = invalid_order_id

        with pytest.raises(ValueError, match="valid Order_ID"):
            calculate_sales_metrics(df)


def test_order_ids_are_trimmed_before_counting_unique_orders():
    df = make_test_transactions().iloc[[0]].copy()
    second_sale = df.copy()
    second_sale.loc[:, "Line_ID"] = "SALE-002"
    second_sale.loc[:, "Order_ID"] = " ORDER-001 "
    df = pd.concat([df, second_sale], ignore_index=True)

    metrics = calculate_sales_metrics(df)

    assert metrics["total_orders"] == 1


def test_overall_profit_margin_is_none_for_negative_net_revenue():
    df = make_test_transactions(return_restocked=False)
    df.loc[1, "Unit_Price"] = 150

    metrics = calculate_sales_metrics(df)

    assert metrics["net_revenue"] == -50.00
    assert metrics["profit_margin_percentage"] is None


def test_invalid_transaction_type_is_rejected():
    df = load_clean_data()

    df.loc[df.index[0], "Transaction_Type"] = "Unknown"

    with pytest.raises(ValueError, match="Transaction_Type"):
        calculate_sales_metrics(df)


# ============================================================
# 2. RETURN AND COST OF GOODS SOLD TESTS
# ============================================================

def test_restocked_return_uses_original_sale_cost():
    df = make_test_transactions(
        return_restocked=True,
        return_cost_price=999,
    )

    metrics = calculate_sales_metrics(df)

    # Original sale cost is 60, not the return row cost of 999.
    assert metrics["sales_cogs"] == 60.00
    assert metrics["restocked_return_cost"] == 60.00
    assert metrics["net_cogs"] == 0.00

    assert metrics["net_revenue"] == 0.00
    assert metrics["gross_profit"] == 0.00


def test_non_restocked_return_does_not_reverse_cogs():
    df = make_test_transactions(
        return_restocked=False,
        return_cost_price=999,
    )

    metrics = calculate_sales_metrics(df)

    assert metrics["sales_cogs"] == 60.00
    assert metrics["restocked_return_cost"] == 0.00
    assert metrics["net_cogs"] == 60.00

    assert metrics["net_revenue"] == 0.00
    assert metrics["gross_profit"] == -60.00


def test_partial_restocked_return_uses_original_cost():
    df = make_test_transactions(
        return_restocked=True,
        return_cost_price=999,
        return_quantity=0.5,
    )

    metrics = calculate_sales_metrics(df)

    assert metrics["gross_returns"] == 50.00
    assert metrics["net_revenue"] == 50.00

    assert metrics["sales_cogs"] == 60.00
    assert metrics["restocked_return_cost"] == 30.00
    assert metrics["net_cogs"] == 30.00

    assert metrics["gross_profit"] == 20.00
    assert metrics["average_order_value"] == 50.00


def test_fully_refunded_order_has_zero_aov_and_no_margin():
    df = make_test_transactions(
        return_restocked=True,
        return_cost_price=999,
    )

    metrics = calculate_sales_metrics(df)

    assert metrics["total_orders"] == 1
    assert metrics["net_revenue"] == 0.00
    assert metrics["average_order_value"] == 0.00
    assert metrics["profit_margin_percentage"] is None


def test_return_without_original_sale_is_rejected():
    df = make_test_transactions()

    df.loc[1, "Original_Line_ID"] = "MISSING-SALE"

    with pytest.raises(ValueError, match="original sale line"):
        calculate_sales_metrics(df)


def test_duplicate_line_ids_are_rejected():
    df = make_test_transactions()

    df.loc[1, "Line_ID"] = "SALE-001"

    with pytest.raises(ValueError, match="Line_ID must be unique"):
        calculate_sales_metrics(df)


# ============================================================
# 3. NEW OPERATIONAL KPI TESTS
# ============================================================

def test_quantity_and_rate_kpis():
    df = make_test_transactions(
        return_restocked=True,
        return_quantity=0.5,
    )

    metrics = calculate_sales_metrics(df)

    assert metrics["quantity_sold"] == 1.0
    assert metrics["quantity_returned"] == 0.5
    assert metrics["net_quantity_sold"] == 0.5

    assert metrics["return_rate_percentage"] == 50.0
    assert metrics["discount_rate_percentage"] == 0.0


def test_fully_returned_quantity_has_100_percent_return_rate():
    df = make_test_transactions(
        return_restocked=True,
        return_quantity=1,
    )

    metrics = calculate_sales_metrics(df)

    assert metrics["quantity_sold"] == 1.0
    assert metrics["quantity_returned"] == 1.0
    assert metrics["net_quantity_sold"] == 0.0

    assert metrics["return_rate_percentage"] == 100.0


def test_zero_gross_sales_has_no_discount_rate():
    df = make_test_transactions()

    df["Unit_Price"] = 0

    metrics = calculate_sales_metrics(df)

    assert metrics["sales_gross"] == 0.0
    assert metrics["discount_rate_percentage"] is None
