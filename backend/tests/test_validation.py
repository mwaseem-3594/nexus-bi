
from pathlib import Path

import pandas as pd

from backend.app.services.validation.validator import (
    validate_dataset,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = (
    PROJECT_ROOT
    / "sample_data"
    / "nexus_bi_retail_test_foundation"
)


def load_clean_data():
    return pd.read_csv(
        DATA_DIR / "retail_sales_clean.csv"
    )


def load_messy_data():
    return pd.read_csv(
        DATA_DIR / "retail_sales_messy.csv"
    )


# HELPER: Create fractional returns for an unreturned sale
def make_fractional_return_dataset(return_quantities):

    df = load_clean_data()

    # Convert Quantity to float before assigning decimals
    df["Quantity"] = df["Quantity"].astype(float)

    # Find all original sale IDs that already have returns
    return_rows = df[
        df["Transaction_Type"] == "Return"
    ]

    existing_return_references = {
        str(value).strip()
        for value in return_rows["Original_Line_ID"].dropna()
    }

    # Find a sale that has not already been returned
    sale_rows = df[
        df["Transaction_Type"] == "Sale"
    ]

    available_sales = sale_rows[
        ~sale_rows["Line_ID"]
        .astype(str)
        .str.strip()
        .isin(existing_return_references)
    ]

    assert not available_sales.empty, (
        "Dataset must contain a sale without existing returns"
    )

    sale_index = available_sales.index[0]

    original_line_id = str(
        df.loc[sale_index, "Line_ID"]
    ).strip()

    # Set original sale quantity to 0.3
    df.loc[sale_index, "Quantity"] = 0.3

    # Reset discount because the quantity has changed
    df.loc[sale_index, "Discount_Amount"] = 0.0

    # Create return transactions
    new_returns = []

    for number, quantity in enumerate(
        return_quantities,
        start=1
    ):

        return_row = df.loc[sale_index].copy()

        return_row["Line_ID"] = (
            f"TEST-DECIMAL-RETURN-{number}"
        )

        return_row["Transaction_Type"] = "Return"

        return_row["Quantity"] = float(quantity)

        return_row["Original_Line_ID"] = original_line_id

        return_row["Restocked"] = False

        # Keep discount valid for the return transaction
        return_row["Discount_Amount"] = 0.0

        new_returns.append(return_row)

    returns_df = pd.DataFrame(new_returns)

    # Add new returns to the original dataset
    df = pd.concat(
        [df, returns_df],
        ignore_index=True
    )

    return df


# TEST 1: Clean dataset passes
def test_clean_dataset_passes():

    df = load_clean_data()

    report = validate_dataset(df)

    assert report["status"] == "passed"
    assert report["error_count"] == 0
    assert report["warning_count"] == 0


# TEST 2: Messy dataset fails
def test_messy_dataset_fails():

    df = load_messy_data()

    report = validate_dataset(df)

    assert report["status"] == "failed"
    assert report["error_count"] > 0

    error_codes = {
        issue["code"] for issue in report["errors"]
    }

    assert "DUPLICATE_LINE_ID" in error_codes
    assert "INVALID_QUANTITY" in error_codes
    assert "BROKEN_RETURN_REFERENCE" in error_codes


# TEST 3: Missing required column
def test_missing_required_column():

    df = load_clean_data().drop(
        columns=["Product_Name"]
    )

    report = validate_dataset(df)

    assert report["status"] == "failed"

    error_codes = {
        issue["code"] for issue in report["errors"]
    }

    assert "MISSING_COLUMNS" in error_codes


# TEST 4: Broken return reference
def test_broken_return_reference():

    df = load_clean_data()

    return_index = df.index[
        df["Transaction_Type"] == "Return"
    ][0]

    df.loc[
        return_index, "Original_Line_ID"
    ] = "INVALID-LINE-ID"

    report = validate_dataset(df)

    error_codes = {
        issue["code"] for issue in report["errors"]
    }

    assert report["status"] == "failed"
    assert "BROKEN_RETURN_REFERENCE" in error_codes


# TEST 5: Duplicate Line_ID values with whitespace
def test_duplicate_line_ids_with_whitespace():

    df = load_clean_data()

    df.loc[
        df.index[0], "Line_ID"
    ] = "DUPLICATE-001"

    df.loc[
        df.index[1], "Line_ID"
    ] = " DUPLICATE-001 "

    report = validate_dataset(df)

    error_codes = {
        issue["code"] for issue in report["errors"]
    }

    assert report["status"] == "failed"
    assert "DUPLICATE_LINE_ID" in error_codes


# TEST 6: Return quantity cannot exceed original sale quantity
def test_return_quantity_exceeds_original_sale():

    df = load_clean_data()

    # Allow fractional quantities in the test
    df["Quantity"] = df["Quantity"].astype(float)

    return_rows = df[
        df["Transaction_Type"] == "Return"
    ]

    assert not return_rows.empty, (
        "Clean dataset must contain a return"
    )

    return_index = return_rows.index[0]

    original_line_id = df.loc[
        return_index, "Original_Line_ID"
    ]

    sale_rows = df[
        (df["Transaction_Type"] == "Sale")
        & (
            df["Line_ID"].astype(str).str.strip()
            == str(original_line_id).strip()
        )
    ]

    assert len(sale_rows) == 1, (
        "Original sale must exist uniquely"
    )

    original_sale_quantity = sale_rows.iloc[0]["Quantity"]

    # Make return quantity greater than original sale
    df.loc[return_index, "Quantity"] = (
        original_sale_quantity + 1
    )

    report = validate_dataset(df)

    assert report["status"] == "failed"


# TEST 7: Multiple returns cannot exceed original sale quantity
def test_multiple_returns_exceed_original_sale_quantity():

    df = load_clean_data()

    df["Quantity"] = df["Quantity"].astype(float)

    return_rows = df[
        df["Transaction_Type"] == "Return"
    ]

    assert len(return_rows) >= 1, (
        "Dataset must contain returns"
    )

    return_index = return_rows.index[0]

    original_line_id = df.loc[
        return_index, "Original_Line_ID"
    ]

    sale_rows = df[
        (df["Transaction_Type"] == "Sale")
        & (
            df["Line_ID"].astype(str).str.strip()
            == str(original_line_id).strip()
        )
    ]

    assert len(sale_rows) == 1, (
        "Original sale must exist uniquely"
    )

    sale_index = sale_rows.index[0]

    original_quantity = df.loc[
        sale_index, "Quantity"
    ]

    # First return = 60% of original sale quantity
    df.loc[
        return_index, "Quantity"
    ] = original_quantity * 0.6

    # Second return = 50% of original sale quantity
    second_return = df.loc[return_index].copy()

    second_return["Line_ID"] = "TEST-SECOND-RETURN"
    second_return["Quantity"] = original_quantity * 0.5

    df = pd.concat(
        [df, pd.DataFrame([second_return])],
        ignore_index=True
    )

    report = validate_dataset(df)

    # Combined return quantity = 110%
    assert report["status"] == "failed"


# TEST 8: Exact fractional returns must pass
def test_fractional_returns_with_exact_decimal_total_pass():

    # Sale quantity = 0.3
    # First return = 0.1
    # Second return = 0.2
    # Total returned = 0.3

    df = make_fractional_return_dataset(
        return_quantities=[0.1, 0.2]
    )

    report = validate_dataset(df)

    assert report["status"] == "passed"
    assert report["error_count"] == 0


# TEST 9: Fractional returns exceeding sale quantity must fail
def test_fractional_returns_exceeding_sale_quantity_fail():

    # Sale quantity = 0.3
    # First return = 0.1
    # Second return = 0.2001
    # Total returned = 0.3001

    df = make_fractional_return_dataset(
        return_quantities=[0.1, 0.2001]
    )

    report = validate_dataset(df)

    assert report["status"] == "failed"
    assert report["error_count"] > 0


# TEST 10: Return category must match the original sale category
def test_return_category_must_match_original_sale():

    df = load_clean_data()

    return_index = df.index[
        df["Transaction_Type"] == "Return"
    ][0]

    original_line_id = str(
        df.loc[return_index, "Original_Line_ID"]
    ).strip()

    sale_rows = df[
        (df["Transaction_Type"] == "Sale")
        & (
            df["Line_ID"].astype(str).str.strip()
            == original_line_id
        )
    ]

    assert len(sale_rows) == 1

    original_category = sale_rows.iloc[0]["Category"]

    other_categories = [
        category
        for category in df["Category"].dropna().unique()
        if str(category).strip() != str(original_category).strip()
    ]

    assert other_categories, (
        "Dataset must contain at least two categories"
    )

    df.loc[
        return_index, "Category"
    ] = other_categories[0]

    report = validate_dataset(df)

    error_codes = {
        issue["code"] for issue in report["errors"]
    }

    assert report["status"] == "failed"
    assert "RETURN_CATEGORY_MISMATCH" in error_codes

    category_issue = next(
        issue
        for issue in report["errors"]
        if issue["code"] == "RETURN_CATEGORY_MISMATCH"
    )

    assert return_index + 2 in category_issue["row_numbers"]


# TEST 11: Return product name must match the original sale
def test_return_product_name_must_match_original_sale():

    df = load_clean_data()

    return_index = df.index[
        df["Transaction_Type"] == "Return"
    ][0]

    original_line_id = str(
        df.loc[return_index, "Original_Line_ID"]
    ).strip()

    sale_rows = df[
        (df["Transaction_Type"] == "Sale")
        & (
            df["Line_ID"].astype(str).str.strip()
            == original_line_id
        )
    ]

    assert len(sale_rows) == 1

    df.loc[
        return_index, "Product_Name"
    ] = "Different Product Name"

    report = validate_dataset(df)

    error_codes = {
        issue["code"] for issue in report["errors"]
    }

    assert report["status"] == "failed"
    assert "RETURN_PRODUCT_NAME_MISMATCH" in error_codes

    name_issue = next(
        issue
        for issue in report["errors"]
        if issue["code"] == "RETURN_PRODUCT_NAME_MISMATCH"
    )

    assert return_index + 2 in name_issue["row_numbers"]


# TEST 12: Product names with surrounding whitespace must match
def test_return_product_name_with_surrounding_whitespace_passes():

    df = load_clean_data()

    return_index = df.index[
        df["Transaction_Type"] == "Return"
    ][0]

    original_line_id = str(
        df.loc[return_index, "Original_Line_ID"]
    ).strip()

    sale_rows = df[
        (df["Transaction_Type"] == "Sale")
        & (
            df["Line_ID"].astype(str).str.strip()
            == original_line_id
        )
    ]

    assert len(sale_rows) == 1

    original_product_name = str(
        sale_rows.iloc[0]["Product_Name"]
    ).strip()

    df.loc[
        return_index, "Product_Name"
    ] = f"  {original_product_name}  "

    report = validate_dataset(df)

    assert report["status"] == "passed"
    assert report["error_count"] == 0


# TEST 13: Return can appear before its original sale in the dataset
def test_return_before_original_sale_in_dataframe_passes():

    df = load_clean_data()

    return_index = df.index[
        df["Transaction_Type"] == "Return"
    ][0]

    original_line_id = str(
        df.loc[return_index, "Original_Line_ID"]
    ).strip()

    sale_rows = df[
        (df["Transaction_Type"] == "Sale")
        & (
            df["Line_ID"].astype(str).str.strip()
            == original_line_id
        )
    ]

    assert len(sale_rows) == 1

    sale_index = sale_rows.index[0]

    return_date = pd.to_datetime(
        df.loc[return_index, "Transaction_Date"]
    )

    sale_date = pd.to_datetime(
        df.loc[sale_index, "Transaction_Date"]
    )

    assert return_date >= sale_date

    return_row = df.loc[[return_index]]
    remaining = df.drop(index=return_index)

    sale_position = remaining.index.get_loc(sale_index)

    reordered_df = pd.concat(
        [
            remaining.iloc[:sale_position],
            return_row,
            remaining.iloc[sale_position:],
        ],
        ignore_index=True,
    )

    reordered_return_position = reordered_df.index[
        reordered_df["Line_ID"].astype(str).str.strip()
        == str(df.loc[return_index, "Line_ID"]).strip()
    ][0]

    reordered_sale_position = reordered_df.index[
        reordered_df["Line_ID"].astype(str).str.strip()
        == original_line_id
    ][0]

    assert reordered_return_position < reordered_sale_position

    report = validate_dataset(reordered_df)

    assert report["status"] == "passed"
    assert report["error_count"] == 0


def test_rejects_overflowed_line_gross():
    dataframe = load_clean_data()

    sale_index = dataframe.index[
        dataframe["Transaction_Type"].eq("Sale")
    ][0]
    sale_position = dataframe.index.get_loc(sale_index)

    numeric_columns = [
        "Quantity",
        "Unit_Price",
        "Cost_Price",
        "Discount_Amount",
    ]

    dataframe[numeric_columns] = dataframe[numeric_columns].astype(float)

    dataframe.loc[
        sale_index,
        numeric_columns,
    ] = [1e308, 1e308, 1e308, 0]

    result = validate_dataset(dataframe)

    assert result["status"] == "failed"
    assert any(
        issue["code"] == "INVALID_LINE_GROSS"
        and sale_position + 2 in issue["row_numbers"]
        for issue in result["errors"]
    )
