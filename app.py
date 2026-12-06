from pathlib import Path

import altair as alt
import numpy as np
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
TAB_TITLES = {"race": "Race", "ethnicity": "Ethnicity", "sex": "Sex"}
COLORS = {
    "Men": "#0068c9", "Women": "#83c9ff",
    "Hispanic": "#0068c9", "Non-Hispanic": "#83c9ff",
    "Asian": "#0068c9", "Black": "#83c9ff", "Other races": "#ff2b2b", "White": "#ffabab",
    "Overall": "#7f7f7f",
}

M_REL = "Relative to overall: multiple of the overall change (1.0 = proportional)"
M_ADD = "Additive: points above or below the overall change"
WINDOW_YEARS = 20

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


@st.cache_data(ttl=3600)
def overview_stats(df, years):
    latest = df.loc[df["rate_yoy"].notna(), "date"].max()
    cutoff = latest - pd.DateOffset(years=years)
    w = df[(df["date"] > cutoff) & df["rate_yoy"].notna() & df["headline_yoy"].notna()].copy()
    w["lg"] = np.log(1 + w["rate_rel_yoy"])      # log of (rate now / rate a year ago)
    w["lo"] = np.log(1 + w["headline_rel_yoy"])  # same for the overall rate
    w = w.dropna(subset=["lg", "lo"])
    rows = []
    for (tab, group), s in w.groupby(["tab", "group"], sort=False):
        rows.append({
            "tab": tab,
            "group": group,
            "additive": (s["rate_yoy"] * s["headline_yoy"]).sum() / (s["headline_yoy"] ** 2).sum(),
            "multiplicative": (s["lg"] * s["lo"]).sum() / (s["lo"] ** 2).sum(),
            "gap": (s["rate_yoy"] - s["headline_yoy"]).abs().mean() * 100,
            "n": len(s),
        })
    return pd.DataFrame(rows), w["date"].min(), latest


def overview():
    stats, first, latest = overview_stats(proc, WINDOW_YEARS)
    vol = stats.groupby("tab")["gap"].mean()
    ranks = vol.rank(ascending=False).astype(int).to_dict()
    phrase = {1: "Most volatile", 2: "Second most volatile", 3: "Least volatile"}

    st.header("How differently are groups affected when unemployment changes?")
    st.write(
        f"Over the last {WINDOW_YEARS} years ({first.strftime('%b %Y')} to "
        f"{latest.strftime('%b %Y')}), how much does each group's unemployment rate move when "
        "the overall rate moves? Two ways of measuring it, each with a baseline of 1.0 "
        "(the group moves in step with the overall rate). Above 1.0 means the group's rate "
        "moves more than the overall rate, below 1.0 means less."
    )
    st.markdown(
        "- **Additive sensitivity:** when the overall rate moves 1 percentage point, "
        "this group's rate moves this many points.\n"
        "- **Multiplicative sensitivity:** when the overall rate changes by 1% in "
        "proportional terms, this group's rate changes by this many percent. If overall "
        "unemployment doubled and a group's quadrupled, this would be 2.0."
    )

    for tab in ["race", "ethnicity", "sex"]:
        s = stats[stats["tab"] == tab].set_index("group").loc[TAB_GROUPS[tab]].reset_index()
        st.subheader(f"{phrase[ranks[tab]]}: {TAB_TITLES[tab]}")
        show = s.rename(columns={
            "group": "Group",
            "additive": "Additive sensitivity",
            "multiplicative": "Multiplicative sensitivity",
        })[["Group", "Additive sensitivity", "Multiplicative sensitivity"]]
        st.dataframe(
            show,
            hide_index=True,
            width="stretch",
            column_config={
                c: st.column_config.NumberColumn(format="%.2f") for c in show.columns[1:]
            },
        )
        add_txt = ", ".join(f"{r['group']} {r['additive']:+.2f}" for _, r in s.iterrows())
        mult_txt = ", ".join(
            f"{r['group']} {np.expm1(r['multiplicative'] * np.log(1.10)) * 100:+.1f}%"
            for _, r in s.iterrows()
        )
        st.caption(
            f"When the overall unemployment rate has risen 1 percentage point, each group's rate "
            f"has typically risen by this many points: {add_txt}."
        )
        st.caption(
            f"When the overall rate has risen 10% (for example from 4.0% to 4.4%), each group's "
            f"rate has typically risen by: {mult_txt}."
        )

    st.subheader("How these figures are calculated")
    st.markdown(
        f"""
- **Window:** {first.strftime('%b %Y')} to {latest.strftime('%b %Y')}, about {WINDOW_YEARS} years,
  using months that have a same-month comparison a year earlier. October 2025 (no household survey
  data during the 2025 federal shutdown) and October 2026 (nothing to compare against) are excluded.
- **Data:** not seasonally adjusted Current Population Survey counts of unemployed people and of the
  labor force, from the BLS Public Data API. A group's rate is unemployed divided by that group's own
  labor force, which already accounts for group size. Each month is compared with the same month a
  year earlier, which removes seasonality.
- **Overall rate:** unemployed divided by the labor force for everyone, from the same data.
- **Additive sensitivity:** for every month in the window, take the group's change in its rate since
  a year earlier (in points) and the overall rate's change (in points). The sensitivity is the
  slope of the line through the origin that best relates the first to the second. It is one
  continuous number: how many points the group's rate moves per point of overall movement.
- **Multiplicative sensitivity:** the same calculation using the natural log of each rate divided by
  its value a year earlier, so it relates proportional changes. It is the same kind of number: how
  many percent the group's rate moves per percent of overall movement (for small changes).
- **Why a fitted slope and not an average of the changes:** gaps above and below the overall change
  cancel out between recessions and recoveries, so a plain average sits near zero for every group.
- **Volatility ranking in the headings:** for each group, take the absolute difference between its
  year-over-year change in rate and the overall year-over-year change, in every month of the window,
  and average those. A category's score is the average across its groups, and the headings rank the
  three categories on it. It measures how far a category's groups typically stray from the overall
  rate, in either direction.
- **Sex, ethnicity and race:** men and women, Hispanic and non-Hispanic, and White, Black, Asian and
  other races, as BLS reports them. Non-Hispanic and Other races are computed by subtraction. The
  three categories overlap (every person falls in one group of each).
- **Limits:** these describe how group rates have moved with the overall rate historically, not why.
  The slopes are dominated by the big shocks of 2008 to 2010 and 2020. Monthly survey estimates
  for small groups (especially Asian and Other races) carry sampling error, so their sensitivities
  are less precise, and part of the Race category's volatility reflects that noise.
"""
    )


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

    st.subheader("How each group's change compares with the overall change")
    c1, c2, c3 = st.columns([2, 1, 2])
    measure = c1.radio("Measure", [M_REL, M_ADD], key=f"measure_{tab}")
    smooth = c2.radio("Smoothing", ["None", "3-month average"], key=f"smooth_{tab}")
    chosen = c3.multiselect("Groups to show", groups, default=groups, key=f"groups_{tab}")

    if not chosen:
        st.info("Select at least one group to show.")
    else:
        dsel = d[d["group"].isin(chosen)]
        d2 = dsel[["date", "group"]].copy()
        if measure == M_REL:
            ratio = (1 + dsel["rate_rel_yoy"]) / (1 + dsel["headline_rel_yoy"])
            d2["value"] = ratio.where(np.isfinite(ratio))
            d2["baseline"] = 1.0
        else:
            d2["value"] = (dsel["rate_yoy"] - dsel["headline_yoy"]) * 100
            d2["baseline"] = 0.0
        d2 = d2.sort_values(["group", "date"])
        if smooth.startswith("3"):
            d2[["value", "baseline"]] = d2.groupby("group")[["value", "baseline"]].transform(
                lambda s: s.rolling(3, min_periods=3).mean()
            )

        lo = min(d2["value"].min(), d2["baseline"].min())
        hi = max(d2["value"].max(), d2["baseline"].max())
        if measure == M_REL:
            scale = alt.Scale(type="log", domain=[lo / 1.05, hi * 1.05])
        else:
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

        if measure == M_REL:
            st.caption(
                "Each value compares how much a group's unemployment rate changed with how much "
                "the overall rate changed, both against the same month a year earlier. 1.0 means "
                "proportional. 2.0 means the group's rate multiplied twice as much as the overall "
                "rate (overall doubled, group quadrupled). 0.5 means half as much. The scale is "
                "logarithmic so 2.0 and 0.5 sit the same distance from 1.0. Groups that start "
                "from a very low rate tend to show larger multiples for the same number of points."
            )
        else:
            st.caption(
                "Each value is the group's change in unemployment rate minus the overall change, "
                "in percentage points. Above zero: the group's rate rose more than the overall "
                "rate (or fell less). Below zero: it rose less (or fell more). Groups that start "
                "from a high rate tend to show larger point moves for the same proportional change."
            )
        st.caption("All panels share one scale.")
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

    # Bar chart 1: each group's rate change, Overall first
    unit = st.radio(
        "Units",
        ["Multiple of year-ago rate (×)", "Percentage points"],
        horizontal=True,
        key=f"unit_{tab}",
    )
    if unit.startswith("Multiple"):
        st.subheader(f"Unemployment rate as a multiple of its {prior} level (1.0 = unchanged)")
        vals = [1 + cur["headline_rel_yoy"].iloc[0]] + (1 + cur["rate_rel_yoy"]).tolist()
        ytitle = "× year-ago rate"
    else:
        st.subheader(f"Change in unemployment rate since {prior} (percentage points)")
        vals = [cur["headline_yoy"].iloc[0] * 100] + (cur["rate_yoy"] * 100).tolist()
        ytitle = "Percentage points"
    change = pd.DataFrame({"group": ["Overall"] + cur["group"].tolist(), "value": vals})
    bars = (
        alt.Chart(change)
        .mark_bar()
        .encode(
            x=alt.X("group:N", sort=change["group"].tolist(), title=None,
                    axis=alt.Axis(labelAngle=0)),
            y=alt.Y("value:Q", title=ytitle),
            color=alt.Color(
                "group:N",
                scale=alt.Scale(domain=list(COLORS), range=list(COLORS.values())),
                legend=None,
            ),
            tooltip=["group", alt.Tooltip("value:Q", format=".2f", title=ytitle)],
        )
    )
    if unit.startswith("Multiple"):
        rule = (
            alt.Chart(pd.DataFrame({"y": [1.0]}))
            .mark_rule(color="#7f7f7f", strokeDash=[4, 3])
            .encode(y="y:Q")
        )
        chart1 = (bars + rule).properties(height=320)
    else:
        chart1 = bars.properties(height=320)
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


def bls_tab():
    st.header("BLS published totals")
    st.write(
        "Raw numbers as published by the Bureau of Labor Statistics, seasonally adjusted. "
        "This dashboard does no calculations on them. They are the two headline figures of "
        "the monthly Employment Situation report."
    )
    wide = raw.pivot(index="date", columns="series_id", values="value")
    st.subheader("Total nonfarm employment (thousands, seasonally adjusted)")
    st.line_chart(wide["CES0000000001"])
    st.subheader("Unemployment rate (%, seasonally adjusted)")
    st.line_chart(wide["LNS14000000"])
    st.caption(
        "Sources: BLS Current Employment Statistics (establishment survey), series "
        "CES0000000001, total nonfarm employment, published in table B-1 of the Employment "
        "Situation release. BLS Current Population Survey (household survey), series "
        "LNS14000000, unemployment rate, published in table A-1 of the same release. "
        "Retrieved through the BLS Public Data API. The unemployment rate has no value for "
        "October 2025 because the household survey was not collected during the 2025 "
        "federal shutdown."
    )


st.title("US Labor Market Dashboard")
st.caption(
    "Source: U.S. Bureau of Labor Statistics, Current Employment Statistics and "
    "Current Population Survey, via the BLS Public Data API."
)

tab_over, tab_race, tab_eth, tab_sex, tab_bls = st.tabs(
    ["Overview", "Race", "Ethnicity", "Sex", "BLS published totals"]
)

with tab_over:
    overview()
with tab_race:
    analysis_tab("race")
    st.caption(
        "'Other races' is the remainder after White, Black and Asian, "
        "so it is small and noisy."
    )
with tab_eth:
    analysis_tab("ethnicity")
with tab_sex:
    analysis_tab("sex")
with tab_bls:
    bls_tab()