import pandas as pd

df = pd.read_csv("data/bls_data.csv", parse_dates=["date"])
print(df.groupby("series_id")["date"].agg(["count", "min", "max"]))
print(df["value"].isna().sum(), "missing values")
print(df[df["value"].isna()].sort_values(["date", "series_id"]))