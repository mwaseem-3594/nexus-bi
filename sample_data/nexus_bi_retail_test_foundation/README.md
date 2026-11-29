# Nexus BI — Retail Test Data Foundation

## Purpose
This package is the deterministic, versioned benchmark for developing and testing Nexus BI's retail analytics engine.

- `retail_sales_clean.csv` / `.xlsx`: trusted baseline for calculations and regression tests.
- `retail_sales_messy.csv` / `.xlsx`: controlled quality-testing copy with documented defects.
- `expected_metrics.json`: independently calculated financial reference values for the clean dataset.
- `defect_manifest.csv`: row-level record of intentionally injected defects.
- `data_dictionary.md`: canonical field definitions and business rules.
- `verification_report.md`: independent verification summary.
- `test_financial_reference.py`: standalone regression tests.

## Dataset size
The clean benchmark contains 5,000 transaction lines: 4,750 Sale lines and 250 Return lines.
The messy benchmark contains those 5,000 rows plus 10 appended exact duplicate rows (5,010 rows total).

## Financial rules
All currency values are Pakistani rupees (PKR). Unit prices exclude tax and shipping. Quantity is positive; Transaction_Type determines whether a line is a sale or return. Returns link to the original sale line and retain the original Order_ID, Unit_Price and Cost_Price. Return discounts are allocated proportionally to returned quantity. Returned cost is reversed only when `Restocked=True`.

Sales and returns are attributed to their actual `Transaction_Date`. Therefore a return in a later month reduces revenue in the return month, not retroactively in the original sale month.

## Important limitations
This is synthetic test data, not real customer or market data. Its return rate, prices, category mix and regional mix are design choices for software testing, not claims about Pakistan's retail market. The model assumes refunds equal the proportional original discounted selling price; no restocking fee, refund adjustment, tax, shipping, payment settlement, or inventory valuation layer is modeled in this MVP dataset.

## Baseline integrity and versioning
The baseline was generated using fixed seed `20261129`. The exact delivered files are frozen by SHA-256 checksums in `SHA256SUMS.json`. Commit these files to version control and do not overwrite them when changing business rules. If the data contract changes, publish a new versioned dataset and update its reference metrics and tests. The delivered regression test file validates key financial values and return-link integrity.
