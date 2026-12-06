import pandas as pd

df = pd.read_csv("data/processed.csv", parse_dates=["date"])

# the shutdown gap: 2025-10 blank everywhere, 2026-10 has levels but no Y/Y
gap = df[df["date"].isin(pd.to_datetime(["2025-10-01", "2026-10-01"]))]
print(gap.groupby("date")[["rate", "yoy_change"]].count())

# COVID shock: rate effects should dwarf composition effects
cols = ["tab", "group", "rate", "share", "yoy_change", "rate_effect", "composition_effect"]
print(df[df["date"] == "2020-04-01"][cols].round(4).to_string(index=False))

cols2 = ["tab", "group", "share", "rate_yoy", "headline_yoy", "excess_impact", "share_of_change"]
print(df[df["date"] == "2020-04-01"][cols2].round(4).to_string(index=False))