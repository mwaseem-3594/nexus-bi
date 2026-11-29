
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

    return_index = df.index[df["Transaction_Type"] == "Return"][0]
    df["Restocked"] = df["Restocked"].astype(object)
    df.loc[return_index, "Restocked"] = "yes"

    with pytest.raises(ValueError, match="Boolean Restocked"):
        calculate_sales_metrics(df)


def test_invalid_transaction_type_is_rejected():
    df = load_clean_data()
    df.loc[df.index[0], "Transaction_Type"] = "Unknown"

    with pytest.raises(ValueError, match="Transaction_Type"):
        calculate_sales_metrics(df)
