
from pathlib import Path
from pprint import pprint

from backend.app.services.ingestion.loader import load_dataset
from backend.app.services.profiling.profiler import profile_dataset


DATA_DIR = (
    Path(__file__).resolve().parents[2]
    / "sample_data"
    / "nexus_bi_retail_test_foundation"
)

# Load clean retail dataset.
dataframe = load_dataset(
    DATA_DIR / "retail_sales_clean.csv"
)

# Generate profiling report.
report = profile_dataset(dataframe)

# Display general information.
print("\n===== DATASET OVERVIEW =====")

print("Rows:", report["row_count"])
print("Columns:", report["column_count"])

print(
    "Duplicate rows:",
    report["duplicate_row_count"]
)

# Display column profiles.
print("\n===== COLUMN PROFILES =====")

pprint(report["columns"], sort_dicts=False)
