import pandas as pd

path = "sample_data/nexus_bi_retail_test_foundation/retail_sales_messy.csv"
df = pd.read_csv(path)

sales = df[df["Transaction_Type"] == "Sale"].copy()
returns = df[df["Transaction_Type"] == "Return"].copy()

sales["Transaction_Date"] = pd.to_datetime(
    sales["Transaction_Date"], errors="coerce"
)
returns["Transaction_Date"] = pd.to_datetime(
    returns["Transaction_Date"], errors="coerce"
)

sales_by_id = {}

for _, row in sales.iterrows():
    key = str(row["Line_ID"]).strip()
    sales_by_id.setdefault(key, []).append(row)

broken = []
ambiguous = []
mismatched = []
before_sale = []
excessive = []

for _, ret in returns.iterrows():
    ref = str(ret["Original_Line_ID"]).strip()

    if ref == "nan" or ref == "":
        continue

    matches = sales_by_id.get(ref, [])

    if not matches:
        broken.append(ret["Line_ID"])
        continue

    if len(matches) > 1:
        ambiguous.append(ret["Line_ID"])
        continue

    sale = matches[0]

    if (
        str(ret["Order_ID"]).strip() != str(sale["Order_ID"]).strip()
        or str(ret["Product_ID"]).strip() != str(sale["Product_ID"]).strip()
    ):
        mismatched.append(ret["Line_ID"])

    if ret["Transaction_Date"] < sale["Transaction_Date"]:
        before_sale.append(ret["Line_ID"])

    total_returned = returns[
        returns["Original_Line_ID"].astype("string").str.strip() == ref
    ]["Quantity"].sum()

    if pd.notna(sale["Quantity"]) and total_returned > sale["Quantity"]:
        excessive.append(ret["Line_ID"])

print("Total sales:", len(sales))
print("Total returns:", len(returns))
print("Broken references:", len(broken), broken[:10])
print("Ambiguous references:", len(ambiguous), ambiguous[:10])
print("Order/product mismatches:", len(mismatched), mismatched[:10])
print("Returns before sale:", len(before_sale), before_sale[:10])
print("Excessive return rows:", len(set(excessive)), list(set(excessive))[:10])
