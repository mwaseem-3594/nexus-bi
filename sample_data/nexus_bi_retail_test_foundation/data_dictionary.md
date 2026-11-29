# Nexus BI Retail Dataset — Data Dictionary

## `Transaction_ID`
- **Type:** string
- **Definition:** Transaction/event identifier. A sale order may contain multiple line rows; each return event has its own transaction ID.

## `Line_ID`
- **Type:** string
- **Definition:** Unique identifier for this transaction line. Must be unique across the dataset.

## `Original_Line_ID`
- **Type:** string / nullable
- **Definition:** For Return rows, identifies the original Sale line. Blank for Sale rows.

## `Order_ID`
- **Type:** string
- **Definition:** Original customer order identifier. Return rows retain the original sale's Order_ID.

## `Transaction_Date`
- **Type:** date (YYYY-MM-DD)
- **Definition:** Date the sale or return occurred. Returns are reported on their actual return date.

## `Transaction_Type`
- **Type:** category
- **Definition:** Sale or Return. Quantity is stored as a positive integer; type determines financial direction.

## `Customer_ID`
- **Type:** string
- **Definition:** Customer identifier. Required in the clean benchmark; may be missing in messy benchmark.

## `Product_ID`
- **Type:** string
- **Definition:** Stable product identifier.

## `Product_Name`
- **Type:** string
- **Definition:** Human-readable product name.

## `Category`
- **Type:** string
- **Definition:** Product category.

## `Quantity`
- **Type:** positive integer
- **Definition:** Number of units on this transaction line. Always positive in valid records.

## `Unit_Price`
- **Type:** decimal PKR
- **Definition:** Original selling price per unit, excluding tax and shipping.

## `Cost_Price`
- **Type:** decimal PKR
- **Definition:** Cost per unit, carried from the original sale to a return.

## `Discount_Amount`
- **Type:** decimal PKR
- **Definition:** Total discount allocated to this line, not per unit. For returns, proportional discount attributable to returned units.

## `Region`
- **Type:** string
- **Definition:** Business region associated with the original transaction.

## `Payment_Method`
- **Type:** category
- **Definition:** Payment method associated with the transaction.

## `Restocked`
- **Type:** boolean / nullable
- **Definition:** Sale rows blank. For returns, true means returned units are restocked and their COGS is reversed.

## Canonical validation rules

1. `Line_ID` must be unique and non-empty.
2. `Transaction_Type` must be exactly `Sale` or `Return`.
3. `Quantity` must be a positive integer.
4. `Unit_Price` and `Cost_Price` must be non-negative; `Unit_Price` is required.
5. `Discount_Amount` must be non-negative and cannot exceed `Quantity * Unit_Price`.
6. Sale rows must have blank `Original_Line_ID` and blank `Restocked`.
7. Return rows must reference an existing Sale `Line_ID`, use the same `Order_ID` and `Product_ID`, and occur on or after the sale date.
8. Cumulative returned quantity for an original sale line must not exceed its sold quantity.
9. Return `Unit_Price` and `Cost_Price` must match the original sale line.
10. Return `Discount_Amount` should equal the proportional discount allocated to returned units (to the nearest paisa).
11. Dates must parse as real calendar dates.
12. Category, region and payment-method values should use controlled vocabularies.

## Financial metric definitions

- **Sales gross:** sum of `Quantity × Unit_Price` for Sale rows.
- **Sales discount:** sum of `Discount_Amount` for Sale rows.
- **Sales revenue:** Sales gross − Sales discount.
- **Gross returns:** sum of `Quantity × Unit_Price` for Return rows.
- **Return discount:** sum of `Discount_Amount` for Return rows.
- **Net returns/refund:** Gross returns − Return discount.
- **Net revenue:** Sales revenue − Net returns/refund.
- **Sales COGS:** sum of `Quantity × Cost_Price` for Sale rows.
- **Restocked return cost reversal:** sum of `Quantity × Cost_Price` for Return rows where `Restocked=True`.
- **Net COGS:** Sales COGS − Restocked return cost reversal.
- **Gross profit:** Net revenue − Net COGS.
- **Profit margin:** Gross profit ÷ Net revenue × 100; undefined when net revenue is zero.
