"""
Australian Economic Dashboard
==============================
Fetches live data from the ABS SDMX-JSON API and the RBA statistics portal,
then produces a clean multi-panel chart of key macroeconomic indicators.

Data sources:
  - ABS SDMX-JSON API  →  api.data.abs.gov.au
  - RBA Statistics CSV →  rba.gov.au/statistics

Usage:
  pip install -r requirements.txt
  python dashboard.py

Author: Gaurav
"""

import io
import warnings
import requests
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.ticker as mticker
from matplotlib.gridspec import GridSpec

warnings.filterwarnings("ignore")

# ── Palette ───────────────────────────────────────────────────────────────────

PALETTE = {
    "cpi":          "#2166ac",
    "unemployment": "#d6604d",
    "cash_rate":    "#1a9641",
    "rba_band":     "#a6dba0",
    "bg":           "#fafafa",
    "grid":         "#e8e8e8",
    "text":         "#2d2d2d",
}

# ── ABS helpers ───────────────────────────────────────────────────────────────

ABS_BASE = "https://api.data.abs.gov.au/data"


def _abs_fetch(dataflow: str, key: str, start: str) -> pd.Series:
    """
    Generic ABS SDMX-JSON fetch.  Returns a pd.Series with a DatetimeIndex.
    """
    url    = f"{ABS_BASE}/{dataflow}/{key}"
    params = {"startPeriod": start, "format": "jsondata"}

    resp = requests.get(url, params=params, timeout=30)
    resp.raise_for_status()

    payload   = resp.json()
    structure = payload["data"]["structure"]
    dataset   = payload["data"]["dataSets"][0]

    # Time dimension is always the observation dimension
    time_values = structure["dimensions"]["observation"][0]["values"]

    # Grab the first (and only) series
    series_key  = next(iter(dataset["series"]))
    obs         = dataset["series"][series_key]["observations"]

    sorted_idx  = sorted(obs.keys(), key=int)
    dates       = [time_values[int(i)]["id"] for i in sorted_idx]
    values      = [obs[i][0] for i in sorted_idx]

    # Parse ABS period strings: "2024-Q1" → quarterly, "2024-01" → monthly
    try:
        index = pd.PeriodIndex(dates).to_timestamp()
    except Exception:
        index = pd.to_datetime(dates)

    return pd.Series(values, index=index, dtype=float, name=dataflow)


def fetch_cpi_yoy() -> pd.Series:
    """
    Quarterly CPI index (All Groups, Australia) from ABS cat. 6401.0.
    Returns the year-on-year percentage change.

    Dimension key: MEASURE.INDEX_TYPE.TSEST.REGION.FREQ
      1    = CPI Index Number
      50   = All groups CPI
      10001 = Australia (All capital cities)
      10   = Original
      Q    = Quarterly
    """
    raw = _abs_fetch("CPI", "1.50.10001.10.Q", "2010-Q1")
    yoy = raw.pct_change(4) * 100          # 4-quarter lag = annual
    yoy.name = "CPI (YoY %)"
    return yoy.dropna()


def fetch_unemployment() -> pd.Series:
    """
    Monthly unemployment rate (%, seasonally adjusted) from ABS cat. 6202.0.

    Dimension key: MEASURE.ADJUSTMENT.SEX.AGE.REGION.FREQ
      1  = Unemployment rate
      20 = Seasonally adjusted
      3  = Persons
      15 = 15 years and over
      AUS = Australia
      M   = Monthly
    """
    s = _abs_fetch("LF", "1.20.3.15.AUS.M", "2010-01")
    s.name = "Unemployment Rate (%)"
    return s.dropna()


# ── RBA helper ────────────────────────────────────────────────────────────────

def fetch_cash_rate() -> pd.Series:
    """
    RBA cash rate target (%) from the publicly available F1 CSV.
    The RBA publishes daily rate decisions; we resample to month-end.
    """
    url  = (
        "https://www.rba.gov.au/statistics/tables/csv/f1-data.csv"
    )
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()

    # The RBA CSV has metadata rows before the actual data; skip until the
    # header row that contains "Description"
    lines = resp.text.splitlines()
    skip  = next(i for i, l in enumerate(lines) if l.startswith("Title"))

    df = pd.read_csv(
        io.StringIO(resp.text),
        skiprows=skip + 3,      # skip Title, Units, Source rows
        parse_dates=[0],
        index_col=0,
        dayfirst=True,
    )

    # Column we want is the cash-rate target — first column
    cr = df.iloc[:, 0].dropna().astype(float)
    cr.index = pd.to_datetime(cr.index)
    cr = cr[cr.index >= "2010-01-01"]
    cr = cr.resample("ME").last()
    cr.name = "Cash Rate Target (%)"
    return cr


# ── Chart ─────────────────────────────────────────────────────────────────────

def build_dashboard(
    cpi: pd.Series,
    unemp: pd.Series,
    cash: pd.Series,
    save_path: str = "aus_economic_dashboard.png",
) -> None:
    """Render a three-panel dashboard and save to disk."""

    fig = plt.figure(figsize=(14, 10), facecolor=PALETTE["bg"])
    fig.suptitle(
        "Australian Macroeconomic Indicators",
        fontsize=18, fontweight="bold", color=PALETTE["text"], y=0.98,
    )
    fig.text(
        0.99, 0.01,
        "Sources: ABS (6401.0, 6202.0) · RBA",
        ha="right", fontsize=8, color="#888888",
    )

    gs = GridSpec(3, 1, figure=fig, hspace=0.45)

    panels = [
        (gs[0], cpi,   PALETTE["cpi"],          "Inflation (CPI, YoY %)",
         "Year-on-year % change", True),
        (gs[1], unemp, PALETTE["unemployment"], "Unemployment Rate",
         "Per cent (%)", False),
        (gs[2], cash,  PALETTE["cash_rate"],    "RBA Cash Rate Target",
         "Per cent (%)", False),
    ]

    for spec, series, colour, title, ylabel, shade_band in panels:
        ax = fig.add_subplot(spec)
        ax.set_facecolor(PALETTE["bg"])
        ax.tick_params(colors=PALETTE["text"])
        for spine in ax.spines.values():
            spine.set_edgecolor(PALETTE["grid"])

        ax.plot(series.index, series.values, color=colour, linewidth=1.8, zorder=3)
        ax.fill_between(series.index, series.values, alpha=0.12, color=colour, zorder=2)

        # Shade the RBA target band (2–3 %) on the CPI panel
        if shade_band:
            ax.axhspan(2, 3, color=PALETTE["rba_band"], alpha=0.35, zorder=1,
                       label="RBA target band (2–3%)")
            ax.axhline(0, color="#aaaaaa", linewidth=0.8, linestyle="--", zorder=1)
            ax.legend(fontsize=8, loc="upper left", frameon=False)

        ax.set_title(title, fontsize=12, fontweight="bold", color=PALETTE["text"],
                     loc="left", pad=6)
        ax.set_ylabel(ylabel, fontsize=9, color=PALETTE["text"])
        ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        ax.xaxis.set_major_locator(mdates.YearLocator(2))
        ax.grid(axis="y", color=PALETTE["grid"], linewidth=0.7, zorder=0)
        ax.grid(axis="x", color=PALETTE["grid"], linewidth=0.4, linestyle=":", zorder=0)

        # Annotate the latest value
        last_date  = series.index[-1]
        last_value = series.iloc[-1]
        ax.annotate(
            f"{last_value:.2f}%",
            xy=(last_date, last_value),
            xytext=(8, 0), textcoords="offset points",
            fontsize=9, fontweight="bold", color=colour,
            va="center",
        )

    plt.savefig(save_path, dpi=150, bbox_inches="tight", facecolor=PALETTE["bg"])
    print(f"  ✓  Saved →  {save_path}")


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    print("\n=== Australian Economic Dashboard ===\n")

    print("Fetching CPI data from ABS …")
    cpi = fetch_cpi_yoy()
    print(f"  ✓  {len(cpi)} quarterly observations  ({cpi.index[0].date()} → {cpi.index[-1].date()})")

    print("Fetching unemployment rate from ABS …")
    unemp = fetch_unemployment()
    print(f"  ✓  {len(unemp)} monthly observations   ({unemp.index[0].date()} → {unemp.index[-1].date()})")

    print("Fetching cash rate target from RBA …")
    cash = fetch_cash_rate()
    print(f"  ✓  {len(cash)} monthly observations   ({cash.index[0].date()} → {cash.index[-1].date()})")

    print("\nBuilding dashboard chart …")
    build_dashboard(cpi, unemp, cash)

    print("\nDone.  Open aus_economic_dashboard.png to view the chart.\n")


if __name__ == "__main__":
    main()
