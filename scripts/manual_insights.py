import pandas as pd

from backend.app.services.insights import analyze_sales_insights


file_path = (
    "sample_data/nexus_bi_retail_test_foundation/"
    "retail_sales_clean.csv"
)

df = pd.read_csv(file_path)

insights = analyze_sales_insights(df)

print("\n===== NEXUS BI: BUSINESS INSIGHTS =====")

for insight in insights:
    print(f"\n{insight['title']}")
    print(insight["message"])
    print("Value:", insight["value"])

assert len(insights) == 5

print("\nAll insight checks passed!")