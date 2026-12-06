from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

PREFIX = {"unemployed": "LNU03", "labor_force": "LNU01"}
TABS = {
    "sex": {"men": "000001", "women": "000002"},
    "ethnicity": {"hispanic": "000009"},                                   # + non_hispanic
    "race": {"white": "000003", "black": "000006", "asian": "032183"},     # + other
}


def build_levels(wide, tab):
    levels = {
        group: pd.DataFrame({m: wide[p + code] for m, p in PREFIX.items()})
        for group, code in TABS[tab].items()
    }
    total = pd.DataFrame({m: wide[p + "000000"] for m, p in PREFIX.items()})
    if tab == "ethnicity":
        levels["non_hispanic"] = total - levels["hispanic"]
    elif tab == "race":
        levels["other"] = total - levels["white"] - levels["black"] - levels["asian"]
    return levels, total


def decompose(levels, total, tab):
    L = total["labor_force"]
    headline = total["unemployed"] / L
    frames = []
    for group, df in levels.items():
        g = pd.DataFrame(index=df.index)
        g["tab"], g["group"] = tab, group
        g["unemployed"], g["labor_force"] = df["unemployed"], df["labor_force"]
        g["rate"] = df["unemployed"] / df["labor_force"]
        g["share"] = df["labor_force"] / L
        g["contribution"] = df["unemployed"] / L          # = rate * share
        g["headline_rate_nsa"] = headline

        prev = g[["rate", "share", "contribution"]].shift(12)   # same month, prior year
        g["yoy_change"] = g["contribution"] - prev["contribution"]
        g["rate_yoy"] = g["rate"] - prev["rate"]
        g["headline_yoy"] = headline - headline.shift(12)

        # midpoint weights, so rate + composition equals the change exactly
        g["rate_effect"] = (g["rate"] - prev["rate"]) * (g["share"] + prev["share"]) / 2
        g["composition_effect"] = (g["share"] - prev["share"]) * (g["rate"] + prev["rate"]) / 2

        # proportional-impact measures
        s_bar = (g["share"] + prev["share"]) / 2
        g["excess_impact"] = g["yoy_change"] - s_bar * g["headline_yoy"]
        g["share_of_change"] = (g["yoy_change"] / g["headline_yoy"]).where(
            g["headline_yoy"].abs() >= 0.005   # blank when the overall change is under 0.5 points
        )
        g["rate_rel_yoy"] = g["rate"] / prev["rate"] - 1
        g["headline_rel_yoy"] = g["headline_rate_nsa"] / g["headline_rate_nsa"].shift(12) - 1
        frames.append(g)
    return pd.concat(frames)


def validate(out, total, tab):
    headline = total["unemployed"] / total["labor_force"]
    cols = ["contribution", "yoy_change", "rate_effect", "composition_effect","excess_impact"]
    sums = out.groupby(level=0)[cols].sum(min_count=1)

    ok = sums["contribution"].notna()
    # tolerance covers rounding in published thousands (men+women can miss total by 1)
    assert np.allclose(sums.loc[ok, "contribution"], headline[ok], atol=5e-5), tab

    ok = sums["yoy_change"].notna()
    assert np.allclose(sums.loc[ok, "yoy_change"], (headline - headline.shift(12))[ok], atol=5e-5), tab
    # the identity itself should be exact
    assert np.allclose(
        (sums["rate_effect"] + sums["composition_effect"])[ok], sums.loc[ok, "yoy_change"], atol=1e-12
    ), tab

    ok2 = sums["excess_impact"].notna()
    assert np.allclose(sums.loc[ok2, "excess_impact"], 0, atol=5e-5), tab

def main():
    df = pd.read_csv(ROOT / "data" / "bls_data.csv", parse_dates=["date"])
    wide = df.pivot(index="date", columns="series_id", values="value").asfreq("MS")

    frames = []
    for tab in TABS:
        levels, total = build_levels(wide, tab)
        out = decompose(levels, total, tab)
        validate(out, total, tab)
        frames.append(out)
        print(f"{tab}: checks passed")

    result = pd.concat(frames).rename_axis("date").reset_index()
    out_path = ROOT / "data" / "processed.csv"
    result.to_csv(out_path, index=False)
    print(f"Saved {len(result)} rows to {out_path}")


if __name__ == "__main__":
    main()