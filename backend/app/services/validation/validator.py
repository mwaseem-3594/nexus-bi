
"""Data-quality validation for Nexus BI retail transaction datasets."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {
    "Transaction_ID",
    "Line_ID",
    "Original_Line_ID",
    "Order_ID",
    "Transaction_Date",
    "Transaction_Type",
    "Customer_ID",
    "Product_ID",
    "Product_Name",
    "Category",
    "Quantity",
    "Unit_Price",
    "Cost_Price",
    "Discount_Amount",
    "Region",
    "Payment_Method",
    "Restocked",
}


def validate_dataset(
    dataframe: pd.DataFrame,
    allowed_categories: list[str] | None = None,
) -> dict:
    """
    Validate the structure and business rules of a Nexus BI retail dataset.

    Row numbers in the report are CSV/Excel row numbers (header is row 1).
    The input DataFrame is never modified.
    """

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")

    errors: list[dict] = []
    warnings: list[dict] = []

    def add_issue(
        severity: str,
        code: str,
        message: str,
        row_numbers: list[int] | None = None,
    ) -> None:

        rows = list(row_numbers) if row_numbers is not None else []

        issue = {
            "code": code,
            "message": message,
            "count": len(rows) if rows else 1,
            "row_numbers": rows,
        }

        if severity == "error":
            errors.append(issue)
        else:
            warnings.append(issue)

    def rows_for(mask: pd.Series) -> list[int]:
        """Convert a positional Boolean mask to spreadsheet row numbers."""

        values = mask.fillna(False).to_numpy(dtype=bool)

        return [
            position + 2
            for position, matched in enumerate(values)
            if matched
        ]

    def normalize_key(value) -> str | None:
        if pd.isna(value):
            return None

        value = str(value).strip()

        return value if value else None

    def to_finite_decimal(value) -> Decimal | None:
        """Convert a value to Decimal safely, returning None if invalid."""

        try:
            result = Decimal(str(value))
        except (InvalidOperation, ValueError, TypeError):
            return None

        if not result.is_finite():
            return None

        return result

    # 1. Required columns.
    missing_columns = sorted(
        REQUIRED_COLUMNS - set(dataframe.columns)
    )

    if missing_columns:
        add_issue(
            "error",
            "MISSING_COLUMNS",
            f"Missing required columns: {missing_columns}",
        )

        return {
            "status": "failed",
            "row_count": len(dataframe),
            "error_count": sum(
                issue["count"] for issue in errors
            ),
            "warning_count": sum(
                issue["count"] for issue in warnings
            ),
            "errors": errors,
            "warnings": warnings,
        }

    # 2. Required values.
    required_fields = [
        "Transaction_ID",
        "Line_ID",
        "Order_ID",
        "Transaction_Date",
        "Transaction_Type",
        "Customer_ID",
        "Product_ID",
        "Product_Name",
        "Category",
        "Quantity",
        "Unit_Price",
        "Cost_Price",
        "Discount_Amount",
        "Region",
        "Payment_Method",
    ]

    for column in required_fields:

        text_values = dataframe[column].astype("string").str.strip()

        missing_mask = (
            dataframe[column].isna()
            | text_values.eq("").fillna(False)
        )

        missing_rows = rows_for(missing_mask)

        if missing_rows:
            add_issue(
                "error",
                "MISSING_REQUIRED_VALUE",
                f"{column} contains missing values.",
                missing_rows,
            )

    # 3. Category consistency (only when an approved list is supplied).
    if allowed_categories is not None:

        valid_categories = {
            str(category).strip().casefold()
            for category in allowed_categories
            if pd.notna(category) and str(category).strip()
        }

        category_values = (
            dataframe["Category"].astype("string").str.strip()
        )

        invalid_category_mask = (
            category_values.notna()
            & category_values.ne("").fillna(False)
            & ~category_values.str.casefold().isin(valid_categories)
        )

        invalid_category_rows = rows_for(invalid_category_mask)

        if invalid_category_rows:
            add_issue(
                "error",
                "INVALID_CATEGORY",
                "Category contains values outside the approved category list.",
                invalid_category_rows,
            )

    # 4. Line_ID must be unique after whitespace normalization.
    normalized_line_ids = (
        dataframe["Line_ID"]
        .astype("string")
        .str.strip()
    )

    duplicate_mask = (
        normalized_line_ids.notna()
        & normalized_line_ids.ne("").fillna(False)
        & normalized_line_ids.duplicated(keep=False)
    )

    duplicate_rows = rows_for(duplicate_mask)

    if duplicate_rows:
        add_issue(
            "error",
            "DUPLICATE_LINE_ID",
            "Line_ID must be unique.",
            duplicate_rows,
        )

    # 5. Transaction type.
    valid_types = {"Sale", "Return"}

    invalid_type_mask = (
        dataframe["Transaction_Type"].notna()
        & ~dataframe["Transaction_Type"].isin(valid_types)
    )

    invalid_type_rows = rows_for(invalid_type_mask)

    if invalid_type_rows:
        add_issue(
            "error",
            "INVALID_TRANSACTION_TYPE",
            "Transaction_Type must be Sale or Return.",
            invalid_type_rows,
        )

    sale_mask = (
        dataframe["Transaction_Type"].eq("Sale").fillna(False)
    )

    return_mask = (
        dataframe["Transaction_Type"].eq("Return").fillna(False)
    )

    # 6. Transaction dates.
    parsed_dates = pd.to_datetime(
        dataframe["Transaction_Date"],
        errors="coerce",
    )

    invalid_date_mask = (
        dataframe["Transaction_Date"].notna()
        & parsed_dates.isna()
    )

    invalid_date_rows = rows_for(invalid_date_mask)

    if invalid_date_rows:
        add_issue(
            "error",
            "INVALID_TRANSACTION_DATE",
            "Transaction_Date contains invalid dates.",
            invalid_date_rows,
        )

    # 7. Numeric values.
    quantity = pd.to_numeric(
        dataframe["Quantity"],
        errors="coerce",
    )

    unit_price = pd.to_numeric(
        dataframe["Unit_Price"],
        errors="coerce",
    )

    cost_price = pd.to_numeric(
        dataframe["Cost_Price"],
        errors="coerce",
    )

    discount = pd.to_numeric(
        dataframe["Discount_Amount"],
        errors="coerce",
    )

    invalid_quantity_mask = (
        quantity.isna()
        | ~np.isfinite(quantity)
        | (quantity <= 0)
    )

    invalid_quantity_rows = rows_for(invalid_quantity_mask)

    if invalid_quantity_rows:
        add_issue(
            "error",
            "INVALID_QUANTITY",
            "Quantity must be a finite positive number.",
            invalid_quantity_rows,
        )

    for column, values in (
        ("Unit_Price", unit_price),
        ("Cost_Price", cost_price),
    ):

        invalid_mask = (
            values.isna()
            | ~np.isfinite(values)
            | (values < 0)
        )

        invalid_rows = rows_for(invalid_mask)

        if invalid_rows:
            add_issue(
                "error",
                f"INVALID_{column.upper()}",
                f"{column} must be a finite nonnegative number.",
                invalid_rows,
            )

    # 8. Discount cannot be negative or exceed the line's gross value.
    with np.errstate(over="ignore", invalid="ignore"):
        line_gross = quantity * unit_price

    valid_line_inputs = (
        quantity.notna()
        & np.isfinite(quantity)
        & (quantity > 0)
        & unit_price.notna()
        & np.isfinite(unit_price)
        & (unit_price >= 0)
    )

    invalid_line_gross_mask = (
        valid_line_inputs
        & ~np.isfinite(line_gross)
    )

    invalid_line_gross_rows = rows_for(invalid_line_gross_mask)

    if invalid_line_gross_rows:
        add_issue(
            "error",
            "INVALID_LINE_GROSS",
            "Quantity multiplied by Unit_Price must produce a finite line gross.",
            invalid_line_gross_rows,
        )

    invalid_discount_mask = (
        discount.isna()
        | ~np.isfinite(discount)
        | (discount < 0)
        | (discount > line_gross)
    )

    invalid_discount_rows = rows_for(invalid_discount_mask)

    if invalid_discount_rows:
        add_issue(
            "error",
            "INVALID_DISCOUNT",
            "Discount must be finite, nonnegative and cannot exceed line gross.",
            invalid_discount_rows,
        )

    # 9. Original_Line_ID rules.
    original_line_values = (
        dataframe["Original_Line_ID"]
        .astype("string")
        .str.strip()
    )

    invalid_sale_reference = (
        sale_mask
        & dataframe["Original_Line_ID"].notna()
        & original_line_values.ne("").fillna(False)
    )

    invalid_return_reference = (
        return_mask
        & (
            dataframe["Original_Line_ID"].isna()
            | original_line_values.eq("").fillna(False)
        )
    )

    invalid_reference_rows = rows_for(
        invalid_sale_reference | invalid_return_reference
    )

    if invalid_reference_rows:
        add_issue(
            "error",
            "INVALID_ORIGINAL_LINE_REFERENCE",
            "Sales must have no original line reference; returns must have one.",
            invalid_reference_rows,
        )

    # 10. Restocked must be an actual Boolean for returns.
    def is_boolean_value(value) -> bool:
        return isinstance(value, (bool, np.bool_))

    valid_boolean_mask = dataframe["Restocked"].map(
        is_boolean_value
    )

    invalid_restocked_mask = (
        return_mask & ~valid_boolean_mask
    )

    invalid_restocked_rows = rows_for(
        invalid_restocked_mask
    )

    if invalid_restocked_rows:
        add_issue(
            "error",
            "INVALID_RESTOCKED_VALUE",
            "Return records must have a Boolean Restocked value (True or False).",
            invalid_restocked_rows,
        )

    unexpected_restocked_mask = (
        sale_mask & dataframe["Restocked"].notna()
    )

    unexpected_restocked_rows = rows_for(
        unexpected_restocked_mask
    )

    if unexpected_restocked_rows:
        add_issue(
            "warning",
            "UNEXPECTED_RESTOCKED_VALUE",
            "Sale records normally should not have a Restocked value.",
            unexpected_restocked_rows,
        )

    # 11. Validate returns against their original sale lines.
    sales_by_line_id: dict[str, list[dict]] = {}

    for position in range(len(dataframe)):

        row = dataframe.iloc[position]

        if row["Transaction_Type"] != "Sale":
            continue

        line_id = normalize_key(row["Line_ID"])

        if line_id is None:
            continue

        sales_by_line_id.setdefault(
            line_id, []
        ).append(
            {
                "order_id": normalize_key(row["Order_ID"]),
                "product_id": normalize_key(row["Product_ID"]),
                "product_name": normalize_key(row["Product_Name"]),
                "category": normalize_key(row["Category"]),
                "date": parsed_dates.iloc[position],
                "quantity": to_finite_decimal(
                    dataframe["Quantity"].iloc[position]
                ),
            }
        )

    broken_reference_rows: list[int] = []
    ambiguous_reference_rows: list[int] = []
    mismatch_rows: list[int] = []
    category_mismatch_rows: list[int] = []
    product_name_mismatch_rows: list[int] = []
    before_sale_rows: list[int] = []

    returned_quantities: dict[
        str, list[tuple[Decimal, int]]
    ] = {}

    for position in range(len(dataframe)):

        row = dataframe.iloc[position]

        if row["Transaction_Type"] != "Return":
            continue

        spreadsheet_row = position + 2

        original_line_id = normalize_key(
            row["Original_Line_ID"]
        )

        if original_line_id is None:
            # Already reported by INVALID_ORIGINAL_LINE_REFERENCE.
            continue

        matching_sales = sales_by_line_id.get(
            original_line_id, []
        )

        if not matching_sales:
            broken_reference_rows.append(spreadsheet_row)
            continue

        if len(matching_sales) > 1:
            ambiguous_reference_rows.append(spreadsheet_row)
            continue

        original_sale = matching_sales[0]

        order_matches = (
            normalize_key(row["Order_ID"])
            == original_sale["order_id"]
        )

        product_matches = (
            normalize_key(row["Product_ID"])
            == original_sale["product_id"]
        )

        if not order_matches or not product_matches:
            mismatch_rows.append(spreadsheet_row)
            continue

        # Return category must match the original sale category.
        return_category = normalize_key(row["Category"])

        if (
            return_category is not None
            and original_sale["category"] is not None
            and return_category != original_sale["category"]
        ):
            category_mismatch_rows.append(spreadsheet_row)

        # Return product name must match the original sale product name.
        return_product_name = normalize_key(row["Product_Name"])

        if (
            return_product_name is not None
            and original_sale["product_name"] is not None
            and return_product_name != original_sale["product_name"]
        ):
            product_name_mismatch_rows.append(spreadsheet_row)

        return_date = parsed_dates.iloc[position]
        sale_date = original_sale["date"]

        if (
            pd.notna(return_date)
            and pd.notna(sale_date)
            and return_date < sale_date
        ):
            before_sale_rows.append(spreadsheet_row)

        return_quantity = quantity.iloc[position]

        if (
            pd.notna(return_quantity)
            and np.isfinite(return_quantity)
            and return_quantity > 0
        ):
            return_quantity_decimal = to_finite_decimal(
                dataframe["Quantity"].iloc[position]
            )

            if (
                return_quantity_decimal is not None
                and return_quantity_decimal > Decimal("0")
            ):
                returned_quantities.setdefault(
                    original_line_id, []
                ).append(
                    (return_quantity_decimal, spreadsheet_row)
                )

    if broken_reference_rows:
        add_issue(
            "error",
            "BROKEN_RETURN_REFERENCE",
            "Return references an original sale line that does not exist.",
            broken_reference_rows,
        )

    if ambiguous_reference_rows:
        add_issue(
            "error",
            "AMBIGUOUS_RETURN_REFERENCE",
            "Return references a Line_ID belonging to multiple sale records.",
            ambiguous_reference_rows,
        )

    if mismatch_rows:
        add_issue(
            "error",
            "RETURN_REFERENCE_MISMATCH",
            "Return order or product does not match the original sale.",
            mismatch_rows,
        )

    if category_mismatch_rows:
        add_issue(
            "error",
            "RETURN_CATEGORY_MISMATCH",
            "Return category does not match the original sale category.",
            category_mismatch_rows,
        )

    if product_name_mismatch_rows:
        add_issue(
            "error",
            "RETURN_PRODUCT_NAME_MISMATCH",
            "Return product name does not match the original sale product name.",
            product_name_mismatch_rows,
        )

    if before_sale_rows:
        add_issue(
            "error",
            "RETURN_BEFORE_SALE",
            "Return date cannot be earlier than the original sale date.",
            before_sale_rows,
        )

    # 12. Cumulative returns cannot exceed the original sold quantity.
    excessive_return_rows: list[int] = []

    for original_line_id, return_records in returned_quantities.items():

        original_sale = sales_by_line_id[original_line_id][0]

        sold_quantity = original_sale["quantity"]

        if (
            sold_quantity is None
            or sold_quantity <= Decimal("0")
        ):
            continue

        total_returned = sum(
            (record[0] for record in return_records),
            Decimal("0"),
        )

        if total_returned > sold_quantity:
            excessive_return_rows.extend(
                record[1] for record in return_records
            )

    if excessive_return_rows:
        add_issue(
            "error",
            "EXCESSIVE_RETURN_QUANTITY",
            "Cumulative returned quantity exceeds the original sold quantity.",
            excessive_return_rows,
        )

    # 13. Final report.
    error_count = sum(
        issue["count"] for issue in errors
    )

    warning_count = sum(
        issue["count"] for issue in warnings
    )

    return {
        "status": "passed" if not errors else "failed",
        "row_count": len(dataframe),
        "error_count": error_count,
        "warning_count": warning_count,
        "errors": errors,
        "warnings": warnings,
    }
