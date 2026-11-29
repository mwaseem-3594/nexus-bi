# Independent Financial Verification

## Result
**PASS** — the clean dataset was recalculated independently using Python's `Decimal` arithmetic over the source records. The reference calculations do not use pandas groupby/aggregation.

## Dataset integrity
- Clean rows: 5,000
- Sale lines: 4,750
- Return lines: 250
- Unique sale line IDs: 4,750
- Unique return line IDs: 250
- All clean `Line_ID` values unique: True
- All return references resolve: True
- Every return matches its original order and product: True
- Return dates are on/after sale dates: True
- Returned quantities do not exceed original sold quantities: True (one return event per selected original line)

## Independently calculated financial reference (PKR)

| Metric | Verified value |
|---|---:|
| Sales gross | 84944421.51 |
| Sales discount | 5561733.98 |
| Sales revenue after discount | 79382687.53 |
| Gross returns | 3253121.24 |
| Return discount | 208879.43 |
| Net returns / refund | 3044241.81 |
| Net revenue | 76338445.72 |
| Sales COGS | 56934638.58 |
| Restocked return cost reversal | 1582415.59 |
| Net COGS | 55352222.99 |
| Gross profit | 20986222.73 |
| Profit margin | 27.4910% |

## Reconciliation checks
- Sales gross − sales discount = sales revenue: **PASS**
- Gross returns − return discount = net returns: **PASS**
- Sales revenue − net returns = net revenue: **PASS**
- Sales COGS − restocked return cost = net COGS: **PASS**
- Net revenue − net COGS = gross profit: **PASS**

## Messy dataset
The messy dataset is deliberately unsuitable for trusted financial reporting until its defects are detected and handled. It contains 117 documented defect injections plus 10 appended duplicate rows. See `defect_manifest.csv`. Do not use its raw financial totals as expected values.
