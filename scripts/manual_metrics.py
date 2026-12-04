import math
import pandas as pd

from backend.app.services.metrics import calculate_sales_metrics


file_path = (
    "sample_data/nexus_bi_retail_test_foundation/"
    "retail_sales_clean.csv"
)

# Load the clean retail dataset
df = pd.read_csv(file_path)

# Calculate business metrics
metrics = calculate_sales_metrics(df)

# Display important results
print("\n===== NEXUS BI: SALES METRICS =====")

for name, value in metrics.items():
    print(f"{name}: {value}")

# Verify results against our reference values
assert math.isclose(
    metrics["net_revenue"],
    76338445.72,
    abs_tol=0.01
)

assert math.isclose(
    metrics["gross_profit"],
    20986222.73,
    abs_tol=0.01
)

assert math.isclose(
    metrics["profit_margin_percentage"],
    27.4910,
    abs_tol=0.0001
)

print("\nAll financial reference checks passed!")