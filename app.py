from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).parent

st.set_page_config(page_title="BLS Labor Dashboard", layout="wide")


@st.cache_data(ttl=3600)
def load_raw():
    return pd.read_csv(ROOT / "data" / "bls_data.csv", parse_dates=["date"])


@st.cache_data(ttl=3600)
def load_processed():
    return pd.read_csv(ROOT / "data" / "processed.csv", parse_dates=["date"])


raw = load_raw()
proc = load_processed()

st.title("US Labor Market Dashboard")
st.caption(
    "Source: U.S. Bureau of Labor Statistics, Current Employment Statistics and "
    "Current Population Survey, via the BLS Public Data API."
)

tab_head, tab_sex = st.tabs(["Headline", "Sex"])

with tab_head:
    wide = raw.pivot(index="date", columns="series_id", values="value")
    st.subheader("Total nonfarm employment (thousands, seasonally adjusted)")
    st.line_chart(wide["CES0000000001"])
    st.subheader("Unemployment rate (%, seasonally adjusted)")
    st.line_chart(wide["LNS14000000"])

with tab_sex:
    st.subheader("Contribution to the unemployment rate, by sex (percentage points, not seasonally adjusted)")
    sex = proc[proc["tab"] == "sex"]
    contrib = sex.pivot(index="date", columns="group", values="contribution") * 100
    st.area_chart(contrib)
    st.caption(
        "October 2025 is missing because the household survey was not collected "
        "during the 2025 federal shutdown."
    )