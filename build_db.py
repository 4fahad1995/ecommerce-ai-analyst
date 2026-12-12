import duckdb
from pathlib import Path

CSV = Path("data/clean/Amazon_Sale_Report.csv")
DB = Path("data/ecommerce.duckdb")

con = duckdb.connect(str(DB))
con.execute("DROP TABLE IF EXISTS orders")
con.execute(f"""
    CREATE TABLE orders AS
    SELECT * FROM read_csv('{CSV.as_posix()}',
        header = true,
        types = {{
            'order_id': 'VARCHAR',
            'date': 'DATE',
            'qty': 'INTEGER',
            'amount': 'DOUBLE',
            'ship_postal_code': 'INTEGER',
            'b2b': 'BOOLEAN'
        }})
""")

print(con.execute(
    "SELECT COUNT(*), MIN(date), MAX(date) FROM orders"
).fetchall())

DICTIONARY = {
    "order_id": "Amazon order number. One order can have several rows (one per item line).",
    "date": "Order date, 2022-03-31 to 2022-06-29.",
    "status": "Detailed order status (13 values).",
    "status_group": "Simplified status: Cancelled, Pending, Shipped, Delivered, Returned, Lost or damaged. 'Shipped' means the order left the warehouse and the final outcome is not recorded.",
    "amount": "Line value in INR. NULL means missing (mostly cancelled lines). 0 appears on about 2,300 non-cancelled lines and is probably a missing price.",
    "qty": "Units ordered on the line. 0 on all cancelled lines, and also on about 100 non-cancelled lines (likely a source error). Max 15.",
    "ship_postal_code": "Delivery PIN code. 0 means missing.",
    "fulfilled_by": "'Easy Ship' for merchant-fulfilled orders, 'Not Applicable' for Amazon-fulfilled ones.",
    "fulfilment": "Who fulfils the order: Amazon or Merchant.",
    "sales_channel": "Where the order was placed: 'Amazon.in' (nearly all lines) or 'Non-Amazon' (124 lines).",
    "ship_service_level": "Shipping speed: Standard or Expedited.",
    "style": "Product style code.",
    "sku": "Stock keeping unit (SKU) of the product.",
    "asin": "Amazon product ID (ASIN).",
    "category": "Product category (Set, Kurta, Western Dress, Top and others).",
    "size": "Product size (S, M, L, XL, 3XL and so on).",
    "courier_status": "Courier state recorded in the source: Shipped, Cancelled or Unshipped. "
                      "It is a separate field from status and does not always agree with it "
                      "(for example, 5,631 cancelled lines show Unshipped). Use status or "
                      "status_group for the order outcome.",
    "currency": "Currency of the amount. Always INR.",
    "ship_city": "Delivery city, stored in uppercase (for example 'PUNE'). NULL when the delivery location is missing.",
    "ship_state": "Delivery state, stored in uppercase (for example 'MAHARASHTRA', 'RAJASTHAN'). NULL when the delivery location is missing.",
    "ship_country": "Delivery country code (for example 'IN'). NULL when the delivery location is missing.",
    "promotion_ids": "Promotions applied. 'No Promotion' if none. Free-text, can contain several promotions.",
    "b2b": "True for business-to-business orders."
}

con.execute("DROP TABLE IF EXISTS column_descriptions")
con.execute("CREATE TABLE column_descriptions (column_name VARCHAR, description VARCHAR)")
con.executemany(
    "INSERT INTO column_descriptions VALUES (?, ?)",
    list(DICTIONARY.items()),
)

print("column_descriptions:", con.execute("SELECT COUNT(*) FROM column_descriptions").fetchone()[0], "rows")

con.close()