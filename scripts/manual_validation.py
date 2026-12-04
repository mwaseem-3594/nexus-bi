import pandas as pd
from backend.app.services.validation.validator import validate_dataset

base = "sample_data/nexus_bi_retail_test_foundation/"

clean_df = pd.read_csv(base + "retail_sales_clean.csv")

# Use the clean dataset as the approved category reference.
allowed_categories = clean_df["Category"].dropna().unique().tolist()

files = [
    "retail_sales_clean.csv",
    "retail_sales_messy.csv"
]

for name in files:
    df = pd.read_csv(base + name)

    result = validate_dataset(
        df,
        allowed_categories=allowed_categories,
    )

    print("\n" + "=" * 50)
    print("DATASET:", name)
    print("=" * 50)

    print("Status:", result["status"])
    print("Rows:", result["row_count"])
    print("Errors:", result["error_count"])
    print("Warnings:", result["warning_count"])

    for issue in result["errors"]:
        print(
            "ERROR:",
            issue["code"],
            "Count:",
            issue["count"],
        )

    for issue in result["warnings"]:
        print(
            "WARNING:",
            issue["code"],
            "Count:",
            issue["count"],
        )
