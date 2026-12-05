import os
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import requests

URL_V1 = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
URL_V2 = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
ROOT = Path(__file__).resolve().parent.parent


def fetch(series_ids, start_year, end_year, api_key=None):
    payload = {
        "seriesid": series_ids,
        "startyear": str(start_year),
        "endyear": str(end_year),
    }
    url = URL_V1
    if api_key:
        payload["registrationkey"] = api_key
        url = URL_V2

    r = requests.post(url, json=payload, timeout=30)
    r.raise_for_status()
    result = r.json()

    print(result["status"], result["message"])
    if result["status"] != "REQUEST_SUCCEEDED":
        raise RuntimeError(result["message"])

    rows = []
    for series in result["Results"]["series"]:
        for d in series["data"]:
            if d["period"] == "M13":  # annual average, not a month
                continue
            rows.append({
                "series_id": series["seriesID"],
                "date": pd.Timestamp(int(d["year"]), int(d["period"][1:]), 1),
                "value": pd.to_numeric(d["value"], errors="coerce"),
            })
    return pd.DataFrame(rows, columns=["series_id", "date", "value"])


def fetch_range(series_ids, start_year, end_year, api_key=None):
    span = 20 if api_key else 10          # years per query limit
    frames = []
    for y in range(start_year, end_year + 1, span):
        frames.append(fetch(series_ids, y, min(y + span - 1, end_year), api_key))
    return pd.concat(frames, ignore_index=True)


def main(start_year=None, end_year=None):
    end_year = end_year or date.today().year
    start_year = start_year or end_year - 2      # default: a recent window
    registry = pd.read_csv(ROOT / "src" / "registry.csv", dtype=str)
    ids = registry["series_id"].tolist()
    api_key = os.environ.get("BLS_API_KEY")   # optional

    df = fetch_range(ids, start_year, end_year, api_key)

    missing = set(ids) - set(df["series_id"])
    if missing:
        raise RuntimeError(f"No data returned for: {sorted(missing)}")

    df = df.merge(registry[["series_id", "units", "source_program"]], on="series_id")

    out = ROOT / "data" / "bls_data.csv"
    out.parent.mkdir(exist_ok=True)
    if out.exists():
        old = pd.read_csv(out, parse_dates=["date"], dtype={"series_id": str})
        df = pd.concat([old, df], ignore_index=True)
    # new pulls win over stored values, so BLS revisions flow through
    df = df.drop_duplicates(["series_id", "date"], keep="last").sort_values(["series_id", "date"])

    df.to_csv(out, index=False)
    print(f"Saved {len(df)} rows to {out}")
    print(df.groupby("series_id")["date"].agg(["count", "min", "max"]))


if __name__ == "__main__":
    start = int(sys.argv[1]) if len(sys.argv) > 1 else None
    main(start_year=start)