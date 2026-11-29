
from pathlib import Path

from backend.app.services.ingestion.loader import load_dataset


DATA_DIR = (
    Path(__file__).resolve().parents[2]
    / "sample_data"
    / "nexus_bi_retail_test_foundation"
)

# Test 1: Load clean CSV.
csv_data = load_dataset(
    DATA_DIR / "retail_sales_clean.csv"
)

print("CSV loaded successfully!")
print("CSV shape:", csv_data.shape)


# Test 2: Load clean Excel.
excel_data = load_dataset(
    DATA_DIR / "retail_sales_clean.xlsx"
)

print("\nExcel loaded successfully!")
print("Excel shape:", excel_data.shape)


# Test 3: Load messy CSV.
messy_data = load_dataset(
    DATA_DIR / "retail_sales_messy.csv"
)

print("\nMessy CSV loaded successfully!")
print("Messy CSV shape:", messy_data.shape)


# Display first five records.
print("\nFirst five records:")
print(csv_data.head())
