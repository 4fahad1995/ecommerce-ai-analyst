import os
import pandas as pd

RAW = "data/raw/Amazon Sale Report.csv"
OUT = "data/clean/Amazon_Sale_Report.csv"

df = pd.read_csv(RAW, low_memory=False)
print(df.shape)

# 1. Drop junk columns first (a unique index makes every row look different,
#    which hides duplicates)
df = df.drop(columns=["index", "Unnamed: 22"])

# 2. snake_case column names, right after loading
df.columns = (df.columns.str.strip().str.lower()
              .str.replace(r"[\s\-]+", "_", regex=True))

# 3. Types
df["date"] = pd.to_datetime(df["date"], format="%m-%d-%y")
df["ship_postal_code"] = df["ship_postal_code"].fillna(0).astype("int64")  # 0 = missing

# 4. Text cleanup
df["category"] = df["category"].str.strip().str.title()
for col in ["ship_city", "ship_state"]:
    df[col] = df[col].str.strip().str.upper()

state_fix = {
    "RAJSHTHAN": "RAJASTHAN", "RAJSTHAN": "RAJASTHAN", "RJ": "RAJASTHAN",
    "ORISSA": "ODISHA", "NL": "NAGALAND", "AR": "ARUNACHAL PRADESH",
    "PB": "PUNJAB", "PUNJAB/MOHALI/ZIRAKPUR": "PUNJAB",
    "PONDICHERRY": "PUDUCHERRY", "NEW DELHI": "DELHI",
}
df["ship_state"] = df["ship_state"].replace(state_fix)

# 5. Fill rules
df["currency"] = df["currency"].fillna("INR")
df["promotion_ids"] = df["promotion_ids"].fillna("No Promotion")
df["fulfilled_by"] = df["fulfilled_by"].fillna("Not Applicable")

# courier_status: fill ONLY blanks, derived from status
blank = df["courier_status"].isna()
df.loc[blank & (df["status"] == "Cancelled"), "courier_status"] = "Cancelled"
df.loc[blank & df["status"].str.startswith("Shipped"), "courier_status"] = "Shipped"
print("courier_status still blank:", df["courier_status"].isna().sum())
# if this is not 0, inspect those rows (likely Pending) and decide, e.g. "Unshipped"

# 6. Derived column
status_grp = {
    "Cancelled": "Cancelled",
    "Pending": "Pending",
    "Pending - Waiting for Pick Up": "Pending",
    "Shipped": "Shipped",
    "Shipped - Picked Up": "Shipped",
    "Shipped - Out for Delivery": "Shipped",
    "Shipping": "Shipped",
    "Shipped - Delivered to Buyer": "Delivered",
    "Shipped - Returned to Seller": "Returned",
    "Shipped - Returning to Seller": "Returned",
    "Shipped - Rejected by Buyer": "Returned",
    "Shipped - Lost in Transit": "Lost or damaged",
    "Shipped - Damaged": "Lost or damaged",
}
df["status_group"] = df["status"].map(status_grp)

# 7. Duplicates (after the index is gone)
df = df.drop_duplicates()

# 8. Checks: the script stops if something is wrong
assert df.duplicated().sum() == 0
assert df["order_id"].notna().all()
assert df["status_group"].notna().all(), "unmapped status value"
assert df["ship_state"].nunique() == 37, df["ship_state"].nunique()
assert len(df) == 128969, len(df)

# 9. Save to a separate folder
os.makedirs("data/clean", exist_ok=True)
df.to_csv(OUT, index=False)
print("saved", df.shape)