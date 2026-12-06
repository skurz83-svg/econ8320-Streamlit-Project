from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).parent
LABELS = {
    "men": "Men", "women": "Women",
    "hispanic": "Hispanic", "non_hispanic": "Non-Hispanic",
    "white": "White", "black": "Black", "asian": "Asian", "other": "Other races",
}
TAB_GROUPS = {
    "sex": ["Men", "Women"],
    "ethnicity": ["Hispanic", "Non-Hispanic"],
    "race": ["White", "Black", "Asian", "Other races"],
}
COLORS = {
    "Men": "#0068c9", "Women": "#83c9ff",
    "Hispanic": "#0068c9", "Non-Hispanic": "#83c9ff",
    "Asian": "#0068c9", "Black": "#83c9ff", "Other races": "#ff2b2b", "White": "#ffabab",
    "Overall": "#7f7f7f",
}

st.set_page_config(page_title="BLS Labor Dashboard", layout="wide")


@st.cache_data(ttl=3600)
def load_raw():
    return pd.read_csv(ROOT / "data" / "bls_data.csv", parse_dates=["date"])


@st.cache_data(ttl=3600)
def load_processed():
    return pd.read_csv(ROOT / "data" / "processed.csv", parse_dates=["date"])


raw = load_raw()
proc = load_processed()
proc["group"] = proc["group"].map(LABELS)


def panel(sub, color, scale, show_x):
    """One group: its line, a dashed baseline, and the gap between them shaded."""
    base = alt.Chart(sub).encode(
        x=alt.X(
            "date:T",
            title=None,
            axis=alt.Axis(format="%Y", labels=show_x, ticks=show_x),
        )
    )
    y_axis = alt.Axis(title=None, minExtent=45)
    area = base.mark_area(opacity=0.25, color=color).encode(
        y=alt.Y("value:Q", scale=scale, axis=y_axis), y2="baseline:Q"
    )
    line = base.mark_line(color=color).encode(
        y=alt.Y("value:Q", scale=scale, axis=y_axis)
    )
    ref = base.mark_line(color="#7f7f7f", strokeDash=[4, 3]).encode(
        y=alt.Y("baseline:Q", scale=scale, axis=y_axis)
    )
    return (area + line + ref).properties(height=130)


def analysis_tab(tab):
    d = proc[proc["tab"] == tab]
    groups = TAB_GROUPS[tab]

    st.subheader("Unemployment rate by group (%, not seasonally adjusted)")
    rates = d.pivot(index="date", columns="group", values="rate") * 100
    rates["Overall"] = d.groupby("date")["headline_rate_nsa"].first() * 100
    st.line_chart(rates, color=[COLORS[c] for c in rates.columns])

    st.subheader("How each group's change compares with the overall change (percentage points)")
    c1, c2, c3 = st.columns([2, 1, 2])
    measure = c1.radio(
        "Measure",
        ["Rate change vs overall (points)", "Excess impact, adjusted for group size (points)"],
        key=f"measure_{tab}",
    )
    smooth = c2.radio("Smoothing", ["None", "3-month average"], key=f"smooth_{tab}")
    chosen = c3.multiselect("Groups to show", groups, default=groups, key=f"groups_{tab}")

    if not chosen:
        st.info("Select at least one group to show.")
    else:
        dsel = d[d["group"].isin(chosen)]
        d2 = dsel[["date", "group"]].copy()
        if measure.startswith("Rate"):
            d2["value"] = dsel["rate_yoy"] * 100
            d2["baseline"] = dsel["headline_yoy"] * 100
        else:
            d2["value"] = dsel["excess_impact"] * 100
            d2["baseline"] = 0.0
        d2 = d2.sort_values(["group", "date"])
        if smooth.startswith("3"):
            d2[["value", "baseline"]] = d2.groupby("group")[["value", "baseline"]].transform(
                lambda s: s.rolling(3, min_periods=3).mean()
            )

        lo = min(d2["value"].min(), d2["baseline"].min())
        hi = max(d2["value"].max(), d2["baseline"].max())
        pad = (hi - lo) * 0.05
        scale = alt.Scale(domain=[lo - pad, hi + pad])

        shown = [g for g in groups if g in chosen]
        for i, g in enumerate(shown):
            st.markdown(
                f"<span style='color:{COLORS[g]}'>&#9632;</span> **{g}**",
                unsafe_allow_html=True,
            )
            st.altair_chart(
                panel(d2[d2["group"] == g], COLORS[g], scale, i == len(shown) - 1),
                width="stretch",
            )

        if measure.startswith("Rate"):
            st.caption(
                "Colored line: the group's change in unemployment rate since the same month a "
                "year earlier. Dashed gray: the overall change. Shaded gap: how much more "
                "(above) or less (below) the group's rate moved. All panels share one scale."
            )
        else:
            st.caption(
                "Colored line: the group's excess impact, meaning how many points of the "
                "overall change it bore above (positive) or below (negative) what its share "
                "of the labor force implies. Dashed gray: zero. All panels share one scale."
            )
    st.caption(
        "Monthly survey estimates are noisy, especially for small groups. "
        "Gaps in the lines: October 2025 has no household survey data (2025 federal "
        "shutdown), so it, and October 2026 in the year-over-year views, can't be shown."
    )

    months = [pd.Timestamp(m) for m in sorted(d.loc[d["yoy_change"].notna(), "date"].unique())]
    month = st.select_slider(
        "Compare this month with the same month a year earlier",
        options=months,
        value=months[-1],
        format_func=lambda m: m.strftime("%b %Y"),
        key=f"month_{tab}",
    )
    cur = d[d["date"] == month]
    prior = (month - pd.DateOffset(years=1)).strftime("%b %Y")

    # Bar chart 1: change in each group's rate, Overall first
    st.subheader(f"Change in unemployment rate since {prior} (percentage points)")
    change = pd.concat(
        [
            pd.DataFrame({"group": ["Overall"], "value": [cur["headline_yoy"].iloc[0] * 100]}),
            pd.DataFrame({"group": cur["group"], "value": cur["rate_yoy"] * 100}),
        ],
        ignore_index=True,
    )
    chart1 = (
        alt.Chart(change)
        .mark_bar()
        .encode(
            x=alt.X("group:N", sort=change["group"].tolist(), title=None,
                    axis=alt.Axis(labelAngle=0)),
            y=alt.Y("value:Q", title="Percentage points"),
            color=alt.Color(
                "group:N",
                scale=alt.Scale(domain=list(COLORS), range=list(COLORS.values())),
                legend=None,
            ),
            tooltip=["group", alt.Tooltip("value:Q", format=".2f", title="pp")],
        )
        .properties(height=320)
    )
    st.altair_chart(chart1, width="stretch")

    # Bar chart 2: rate effect vs composition effect, Overall first
    st.subheader("What drove the change in the overall rate (percentage points)")
    drv = pd.concat(
        [
            pd.DataFrame({
                "group": ["Overall"],
                "rate_effect": [cur["rate_effect"].sum()],
                "composition_effect": [cur["composition_effect"].sum()],
            }),
            cur[["group", "rate_effect", "composition_effect"]],
        ],
        ignore_index=True,
    )
    order = drv["group"].tolist()
    long = drv.melt(id_vars="group", var_name="effect", value_name="value")
    long["value"] = long["value"] * 100
    long["effect"] = long["effect"].map(
        {"rate_effect": "Rate effect", "composition_effect": "Composition effect"}
    )
    chart2 = (
        alt.Chart(long)
        .mark_bar()
        .encode(
            x=alt.X("group:N", sort=order, title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("value:Q", title="Percentage points"),
            color=alt.Color("effect:N", title=None, legend=alt.Legend(orient="bottom")),
            tooltip=["group", "effect", alt.Tooltip("value:Q", format=".2f", title="pp")],
        )
        .properties(height=320)
    )
    st.altair_chart(chart2, width="stretch")
    st.caption(
        "Rate effect: the group's own unemployment rate changed. "
        "Composition effect: the group's share of the labor force changed. "
        "The Overall bar is the sum across groups."
    )


st.title("US Labor Market Dashboard")
st.caption(
    "Source: U.S. Bureau of Labor Statistics, Current Employment Statistics and "
    "Current Population Survey, via the BLS Public Data API."
)

tab_head, tab_sex, tab_eth, tab_race = st.tabs(["Headline", "Sex", "Ethnicity", "Race"])

with tab_head:
    wide = raw.pivot(index="date", columns="series_id", values="value")
    st.subheader("Total nonfarm employment (thousands, seasonally adjusted)")
    st.line_chart(wide["CES0000000001"])
    st.subheader("Unemployment rate (%, seasonally adjusted)")
    st.line_chart(wide["LNS14000000"])

with tab_sex:
    analysis_tab("sex")
with tab_eth:
    analysis_tab("ethnicity")
with tab_race:
    analysis_tab("race")
    st.caption(
        "'Other races' is the remainder after White, Black and Asian, "
        "so it is small and noisy."
    )