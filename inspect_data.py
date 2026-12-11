import pandas as pd
df = pd.read_csv("data/raw/Amazon Sale Report.csv", low_memory=False)
print(df.shape)
print(df.columns.tolist())
print(df.isna().sum())
print(df.head())

print(df.dtypes)