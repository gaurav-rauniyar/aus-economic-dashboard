# Australian Economic Dashboard

A lightweight Python tool that pulls live data from the **ABS** and **RBA** public APIs and produces a clean, annotated chart of Australia's key macroeconomic indicators.

![Dashboard preview](aus_economic_dashboard.png)

---

## Indicators tracked

| Indicator | Source | Frequency |
|---|---|---|
| CPI inflation (year-on-year %) | ABS cat. 6401.0 | Quarterly |
| Unemployment rate (%, s.a.) | ABS cat. 6202.0 | Monthly |
| RBA cash rate target (%) | RBA Statistical Table F1 | Daily → monthly |

The CPI panel shades the RBA's 2–3% inflation target band so you can immediately see how far headline inflation has deviated from target — useful context for anyone analysing the post-COVID tightening cycle.

---

## Quickstart

```bash
git clone https://github.com/<your-username>/aus-economic-dashboard.git
cd aus-economic-dashboard
pip install -r requirements.txt
python dashboard.py
```

The script fetches data directly from the ABS and RBA — no API keys or account registration required.  The chart is saved as `aus_economic_dashboard.png`.

---

## How it works

```
dashboard.py
├── fetch_cpi_yoy()       → ABS SDMX-JSON API (dataflow: CPI)
├── fetch_unemployment()  → ABS SDMX-JSON API (dataflow: LF)
├── fetch_cash_rate()     → RBA public CSV (Table F1)
└── build_dashboard()     → matplotlib multi-panel chart
```

The ABS SDMX-JSON API returns structured time-series data without requiring authentication.  The function `_abs_fetch()` is a thin wrapper that handles pagination, period-string parsing (quarterly `2024-Q1` vs monthly `2024-01`), and conversion to a `pandas.Series` with a `DatetimeIndex`.

For the RBA cash rate the raw file is a daily series with decisions recorded on change dates; it is resampled to month-end to align with the ABS Labour Force frequency.

---

## Extending this project

Some directions worth exploring:

- **Add GDP growth** (ABS cat. 5206.0, dataflow `NA`) alongside the existing indicators
- **Recession shading** — overlay NBER-style grey bands for periods when the RBA was in a tightening cycle
- **Export to Excel** with `pandas.ExcelWriter` so the charts can be embedded in policy briefs
- **Streamlit app** — wrap `dashboard.py` in a simple Streamlit UI for interactive date-range filtering

---

## Data licences

ABS data is published under the [Creative Commons Attribution 4.0 licence](https://creativecommons.org/licenses/by/4.0/).  RBA statistical tables are published under a [copyright notice](https://www.rba.gov.au/copyright/) that permits non-commercial use with attribution.

---

## Dependencies

```
requests   ≥ 2.31
pandas     ≥ 2.1
matplotlib ≥ 3.8
openpyxl   ≥ 3.1   (optional — required only if you add Excel export)
```
