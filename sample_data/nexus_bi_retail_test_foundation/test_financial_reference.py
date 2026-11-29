"""Regression checks for the Nexus BI clean retail benchmark."""
from decimal import Decimal
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).parent
DATA = pd.read_csv(ROOT / "retail_sales_clean.csv", dtype={"Transaction_ID": str, "Line_ID": str, "Original_Line_ID": str, "Order_ID": str})
EXPECTED = json.loads((ROOT / "expected_metrics.json").read_text(encoding="utf-8"))

def dec_sum(series):
    return sum((Decimal(str(x)) for x in series), Decimal("0"))

def test_row_counts_and_unique_line_ids():
    assert len(DATA) == EXPECTED["row_counts"]["total_transaction_lines"]
    assert DATA["Line_ID"].is_unique
    assert (DATA["Transaction_Type"] == "Sale").sum() == EXPECTED["row_counts"]["sale_lines"]
    assert (DATA["Transaction_Type"] == "Return").sum() == EXPECTED["row_counts"]["return_lines"]

def test_financial_reference_values():
    sales = DATA[DATA.Transaction_Type == "Sale"]
    returns = DATA[DATA.Transaction_Type == "Return"]
    m = EXPECTED["financial_metrics"]

    sales_gross = dec_sum(sales["Quantity"] * sales["Unit_Price"])
    sales_discount = dec_sum(sales["Discount_Amount"])
    returns_gross = dec_sum(returns["Quantity"] * returns["Unit_Price"])
    return_discount = dec_sum(returns["Discount_Amount"])
    sales_cogs = dec_sum(sales["Quantity"] * sales["Cost_Price"])
    restocked = returns[returns["Restocked"].astype(str).str.lower() == "true"]
    restocked_cost = dec_sum(restocked["Quantity"] * restocked["Cost_Price"])

    net_revenue = sales_gross - sales_discount - (returns_gross - return_discount)
    net_cogs = sales_cogs - restocked_cost
    gross_profit = net_revenue - net_cogs
    assert f"{sales_gross:.2f}" == m["sales_gross"]
    assert f"{sales_discount:.2f}" == m["sales_discount"]
    assert f"{net_revenue:.2f}" == m["net_revenue"]
    assert f"{net_cogs:.2f}" == m["net_cogs"]
    assert f"{gross_profit:.2f}" == m["gross_profit"]

def test_return_references_and_dates():
    sales = DATA[DATA.Transaction_Type == "Sale"].set_index("Line_ID")
    returns = DATA[DATA.Transaction_Type == "Return"]
    assert returns["Original_Line_ID"].isin(sales.index).all()
    for _, r in returns.iterrows():
        original = sales.loc[r["Original_Line_ID"]]
        assert r["Order_ID"] == original["Order_ID"]
        assert r["Product_ID"] == original["Product_ID"]
        assert pd.Timestamp(r["Transaction_Date"]) >= pd.Timestamp(original["Transaction_Date"])
