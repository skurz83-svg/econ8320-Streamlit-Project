# BLS Labor Dashboard

An interactive dashboard showing how changes in the overall US unemployment rate affect different groups differently, by race, ethnicity and sex. Built with Python and Streamlit on data from the Bureau of Labor Statistics (BLS) Public Data API, and refreshed automatically with GitHub Actions each month when new labor statistics are released.

**Live dashboard:** <LIVE_APP_URL>

Built by Kurz ([@skurz83-svg](https://github.com/skurz83-svg)) for Econ 8320, Tools for Data Analysis.

## What the dashboard shows

| Tab | What's in it |
|---|---|
| **Overview** | For each of race, ethnicity and sex: how much each group's unemployment rate has moved when the overall rate moved over the last 20 years, measured two ways (additive and multiplicative), with the method of calculation stated at the bottom. |
| **Race** | White, Black, Asian and Other races. |
| **Ethnicity** | Hispanic and Non-Hispanic. |
| **Sex** | Men and Women. |
| **BLS published totals** | The two headline figures exactly as published, seasonally adjusted: total nonfarm employment and the unemployment rate. No calculations. |

Each group tab has:

- Unemployment rate by group over time, against the overall rate.
- Stacked panels (one per group, shared scale) showing how each group's year-over-year change compares with the overall change, with a choice of **relative** (a multiple of the overall change, where 1.0 is proportional) or **additive** (points above or below the overall change) views, optional 3-month smoothing, and a group picker.
- A month slider with bar charts for the selected month: each group's rate as a multiple of its level a year earlier (or the change in points), and the split of the overall change into a rate effect and a composition effect.

### Reading the Overview

- **Additive sensitivity:** when the overall unemployment rate moves 1 percentage point, this group's rate moves this many points.
- **Multiplicative sensitivity:** when the overall rate changes by 1% in proportional terms, this group's rate changes by this many percent. If overall unemployment doubled and a group's quadrupled, this would be 2.0.

For both, 1.0 means the group moves in step with the overall rate.

## Data

All data comes from the BLS Public Data API (`api.bls.gov`). Sixteen series are pulled, listed in `src/registry.csv`:

| Series | Description |
|---|---|
| `CES0000000001` | Total nonfarm employment, thousands, seasonally adjusted (Current Employment Statistics) |
| `LNS14000000` | Unemployment rate, percent, seasonally adjusted (Current Population Survey) |
| `LNU03xxxxxx` | Number of unemployed, thousands, **not** seasonally adjusted (CPS) |
| `LNU01xxxxxx` | Civilian labor force, thousands, **not** seasonally adjusted (CPS) |

The `xxxxxx` suffixes for the `LNU` series are `000000` total, `000001` men, `000002` women, `000003` White, `000006` Black or African American, `032183` Asian, and `000009` Hispanic or Latino. Coverage runs from January 2003 (the Asian series begins in 2003, and BLS changed its race categories that year) to the latest release.

**Known gap:** the household survey (CPS) was not collected in October 2025 because of the federal government shutdown, so all CPS series are blank for that month. The data keeps the blank instead of filling it. Every year-over-year comparison involving October 2025 or October 2026 is therefore unavailable, and the dashboard says so.

## How it works

```
GitHub Actions (daily, days 1-14 of each month)
   -> src/collect.py   pull a recent window from the BLS API, merge into data/bls_data.csv
   -> src/clean.py     derive groups and measures, validate, write data/processed.csv
   -> commit changed data files to the repository
Streamlit Community Cloud redeploys from the repository; app.py only reads the data files
```

- **`src/collect.py`** pulls the current year and the two before it, requesting years in chunks that respect the API's limits. New values overwrite stored ones for the same series and month, so BLS revisions flow through. It stops with an error if any series comes back empty, and it records units and source program for each series.
- **`src/clean.py`** builds the derived groups and measures (below) and checks its own arithmetic: contributions must sum to the overall rate, and the rate and composition effects must sum to the year-over-year change. The run fails if they don't.
- **`.github/workflows/collect.yml`** runs the two scripts on a schedule and can also be started by hand (Actions tab, "Run workflow"; leave the year blank for the normal recent window, or enter `2003` for a full refresh). The schedule covers days 1 to 14 of each month at 14:00 UTC, which includes the usual first-Friday release, and the job only commits when the data changed. A gate step switches the schedule off after 2027-12-15. Runs queue instead of overlapping.
- **`app.py`** reads `data/bls_data.csv` and `data/processed.csv` and never calls the API. Loaded data is cached for an hour.

## Methods

**Rates and comparisons.** A group's unemployment rate is its unemployed count divided by its own labor force, which already accounts for group size. The group views use not seasonally adjusted CPS levels and compare each month with the same month a year earlier, which removes seasonality and keeps the pieces additive. The Overview's overall rate is computed from the same data, so groups and the overall rate are consistent. The BLS totals tab shows the published seasonally adjusted headline rate, which is slightly different.

**Derived groups.** Non-Hispanic is total minus Hispanic. Other races is total minus White, Black and Asian. Men and women, Hispanic and non-Hispanic, and the race groups are three separate views, and every person falls in one group of each, so they should not be added together.

**Contributions and effects.** A group's contribution is its unemployed count divided by the total labor force, so contributions add up to the overall rate. Each group's year-over-year change in contribution is split into a rate effect (its own rate changed) and a composition effect (its share of the labor force changed), using midpoint weights so the two sum exactly to the change.

**Sensitivities (Overview).** For every month in a 20-year window that has a same-month comparison, take the group's year-over-year change in rate and the overall rate's change. The additive sensitivity is the slope of the line through the origin relating the first to the second. The multiplicative sensitivity is the same calculation using the natural log of each rate divided by its value a year earlier. A fitted slope is used instead of a plain average of the changes because gaps above and below the overall change cancel between recessions and recoveries, which would put every group near zero.

**Volatility ranking.** The Overview headings rank the three categories by the average absolute difference between a group's year-over-year change and the overall change, averaged across the category's groups. The wording of each heading follows the computed ranking.

## Limitations

- The figures describe how group rates have historically moved with the overall rate. They don't explain why.
- The sensitivities are dominated by the large shocks of 2008 to 2010 and 2020.
- The additive and multiplicative views can disagree. Groups with a low starting rate show larger multiples for the same number of points, and groups with a high starting rate show larger point moves for the same proportional change. Neither is the true measure of vulnerability, which is why both are shown.
- Monthly CPS estimates for small groups, especially Asian and Other races, carry sampling error. Part of the Race category's volatility is that noise.
- BLS documents a change in the household survey's statistical weighting connected to the missing October 2025 month, so comparisons spanning late 2025 deserve some caution.

## Run it yourself

Requires Python 3.12 or newer.

```
git clone https://github.com/skurz83-svg/econ8320-Streamlit-Project
cd econ8320-Streamlit-Project
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python src/collect.py           # pulls the recent window and merges into data/bls_data.csv
python src/clean.py             # rebuilds data/processed.csv
streamlit run app.py
```

The collection script works without an API key. Without one, BLS limits you to 25 requests a day, 25 series per request and 10 years per request, which this project stays within. To use a registered key, set a `BLS_API_KEY` environment variable (in GitHub, as a repository secret); the script switches to the higher-limit endpoint automatically.

## Repository layout

```
.
├── app.py                        Streamlit dashboard (reads data files only)
├── requirements.txt
├── data/
│   ├── bls_data.csv              raw series: series_id, date, value, units, source_program
│   └── processed.csv             derived groups, rates, shares, year-over-year measures
├── src/
│   ├── collect.py                BLS API collection and merge
│   ├── registry.csv              the series pulled
│   ├── clean.py                  derived series, measures and validation checks
│   ├── check_coverage.py         helper: coverage and missing values in the raw file
│   └── check_processed.py        helper: spot checks on the processed file
└── .github/workflows/collect.yml scheduled and manual data refresh
```

## Source

U.S. Bureau of Labor Statistics, Current Employment Statistics and Current Population Survey, retrieved through the BLS Public Data API. This project is not endorsed or certified by the BLS.
