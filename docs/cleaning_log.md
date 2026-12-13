# Data Cleaning Log

Cleaning log for the Amazon India e-commerce order data used in this project.
The script `clean_data.py` reproduces every step below from the raw file.

## Source

- **Dataset:** E-Commerce Sales Dataset (Kaggle, `thedevastator/unlock-profits-with-e-commerce-sales-data`)
- **File used:** `Amazon Sale Report.csv` (order-level data)
- **Link:** https://www.kaggle.com/datasets/thedevastator/unlock-profits-with-e-commerce-sales-data
- **License:** Other
- **Dataset version / download date:** Downloaded: 2026-12-08. Files in the download are dated 2022-12-03.
- **Raw size:** 128,975 rows, 24 columns
- **Final size:** 128,969 rows, 23 columns, 120,378 distinct orders
- **Date range:** 2022-03-31 to 2022-06-29

The raw file is never modified. Cleaned output goes to `data/clean/Amazon_Sale_Report.csv`, which is loaded into DuckDB by `build_db.py`.

## Granularity

Each row is one **order line** (one item on an order), not one order. One order can have several rows, so 128,969 rows correspond to 120,378 distinct orders. Counting orders requires `COUNT(DISTINCT order_id)`.

## Cleaning steps

| # | Problem found | Rows affected | Action | Why |
|---|---------------|---------------|--------|-----|
| 1 | `index` column is a leftover row counter | all | Dropped | Not real data. It also made every row look unique, which hid duplicates, so it must be dropped before de-duplicating. |
| 2 | `Unnamed: 22` is a junk header | 49,050 NULL, rest populated | Dropped | No meaningful column name. TODO: note what the values contained. |
| 3 | Column names mixed case, spaces and hyphens (`Sales Channel ` had a trailing space) | 24 columns | Renamed to snake_case | Avoids quoting in SQL and a trailing-space bug. |
| 4 | `date` stored as text in `MM-DD-YY` format | all | Converted to a real date | Needed for date filters and grouping. |
| 5 | `category` casing inconsistent | all | Trimmed whitespace and applied title case | Consistent values for grouping. |
| 6 | `ship_city` and `ship_state` inconsistent casing and whitespace | all | Trimmed and uppercased | Consistent values for grouping and matching. |
| 7 | State spelling variants and aliases | 97 | Merged into one spelling (see table below) | Without this, "orders from Rajasthan" misses rows. 47 distinct states became 37. |
| 8 | `ship_postal_code` missing | 33 | Filled with 0 and stored as integer | Keeps an integer column. **0 means missing.** Documented in the data dictionary. |
| 9 | `currency` missing | 7,795 | Filled with `INR` | Every row that had a currency was INR. |
| 10 | `promotion_ids` missing | 49,153 | Filled with `No Promotion` | Blank means no promotion was applied. |
| 11 | `fulfilled_by` missing | 89,698 | Filled with `Not Applicable` | Blank occurs exactly on the Amazon-fulfilled rows, so it means the field does not apply. It is not an unknown. |
| 12 | `courier_status` missing | 6,872 | Filled only where blank, derived from `status`: Cancelled becomes Cancelled, any Shipped status becomes Shipped | Original values are kept where present. Derived values are an assumption. |
| 13 | No simple way to group the 13 detailed statuses | all | Added `status_group` column | Gives the agent one column for outcomes (see mapping below). |
| 14 | Exact duplicate rows | 6 | Dropped (3 shipped, 3 cancelled) | Identical in every column and adjacent in the file, so likely double entries from the export. |

### State spelling fixes

| Raw value | Merged into |
|-----------|-------------|
| RAJSHTHAN, RAJSTHAN, RJ | RAJASTHAN |
| ORISSA | ODISHA |
| NL | NAGALAND |
| AR | ARUNACHAL PRADESH |
| PB, PUNJAB/MOHALI/ZIRAKPUR | PUNJAB |
| PONDICHERRY | PUDUCHERRY |
| NEW DELHI | DELHI |

Left unchanged on purpose: `APO` (1 row, probably a military postal address) and `DADRA AND NAGAR` (70 rows, name looks truncated but the correct value is not certain).

### status_group mapping

| status_group | Raw statuses included |
|--------------|-----------------------|
| Cancelled | Cancelled |
| Pending | Pending, Pending - Waiting for Pick Up |
| Shipped | Shipped, Shipped - Picked Up, Shipped - Out for Delivery, Shipping |
| Delivered | Shipped - Delivered to Buyer |
| Returned | Shipped - Returned to Seller, Shipped - Returning to Seller, Shipped - Rejected by Buyer |
| Lost or damaged | Shipped - Lost in Transit, Shipped - Damaged |

Plain `Shipped` means the order left the warehouse and the final outcome is not recorded. It does not mean delivered.

## Decisions: data left as it is

These problems were found and deliberately not fixed, because the correct value cannot be determined from the data.

| Issue | Rows | Decision |
|-------|------|----------|
| `amount` is NULL | 7,792 (7,563 cancelled, 229 not cancelled) | Left as NULL. Averages and sums ignore NULLs, so missing amounts do not drag results down. |
| `amount` is 0 on non-cancelled lines | 2,343 | Kept as 0. Probably a missing price in the source, but not certain. Documented in the data dictionary. |
| `qty` is 0 on non-cancelled lines | 106 (93 Shipped, 8 Delivered, 3 Returned, 2 Pending) | Left as is. Looks like a source error. Units sold therefore excludes these lines. |
| `courier_status` disagrees with `status` | about 230 non-cancelled lines (123 shipped lines show Unshipped, 93 shipped lines show Cancelled, 10 pending lines show Shipped, 2 show Cancelled) | Left as is. Changing either field would invent data. The agent is told to use `status` or `status_group` for outcomes. |
| `courier_status` is Unshipped on cancelled lines | 5,631 | Left as is. Plausible, since these were never sent. |
| `ship_city`, `ship_state`, `ship_country` are NULL | 33 | Left as NULL (postal code is 0 on the same rows). |

## Validation

`clean_data.py` ends with assertions that stop the script if any of these fail:

- No duplicate rows remain.
- `order_id` has no missing values.
- Every `status` maps to a `status_group`.
- Exactly 37 distinct `ship_state` values.
- Exactly 128,969 rows.

After loading, `build_db.py` prints the row count and date range (128,969 rows, 2022-03-31 to 2022-06-29).

TODO: All 24 reference queries in `evals/questions.json` were run against `data/ecommerce.duckdb` with `check_reference.py`. All 24 results match the expected values (24/24, checked on 2026-12-11).

## Lessons

- Drop a row-counter column **before** de-duplicating, or duplicates look unique. This cost time during this project.
- Blank does not always mean unknown. `fulfilled_by` and `promotion_ids` were blank because the field did not apply.
- Document every fill rule. Filled values look like real data to anyone querying the table.
