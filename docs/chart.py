"""Redraw the README chart: pip install eurodata matplotlib, then python docs/chart.py"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

import eurodata

SERIES = {"EE": ("Estonia", "#257de0"), "LV": ("Latvia", "#f47230"), "LT": ("Lithuania", "#00b894")}
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"

df = eurodata.get("inflation", country=list(SERIES), start="2015")
latest = df["date"].max()

fig, ax = plt.subplots(figsize=(9, 4.6), dpi=200, facecolor="white")
for code, (name, color) in SERIES.items():
    one = df[df["country"] == code]
    ax.plot(one["date"], one["value"], color=color, linewidth=2, label=name)
    last = one.dropna(subset=["value"]).iloc[-1]
    ax.annotate(
        f"{name} {last['value']:.1f}%",
        (last["date"], last["value"]),
        xytext=(8, {"EE": 4, "LV": -4}.get(code, 0)),  # keep close labels apart
        textcoords="offset points",
        va="center",
        fontsize=9,
        color=INK,
    )

ax.axhline(0, color=MUTED, linewidth=0.8)
ax.grid(axis="y", color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
ax.spines[:].set_visible(False)
ax.tick_params(length=0, colors=MUTED, labelsize=9)
ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
ax.legend(loc="upper left", frameon=False, fontsize=9, labelcolor=INK)
fig.text(0.02, 0.955, "Inflation in the Baltic states", fontsize=13, color=INK, weight="bold")
fig.text(
    0.02,
    0.905,
    f"HICP, % change on a year earlier, monthly to {latest:%B %Y}. Source: Eurostat.",
    fontsize=9,
    color=MUTED,
)
fig.subplots_adjust(left=0.06, right=0.84, top=0.86, bottom=0.08)
fig.savefig(Path(__file__).with_name("baltic_inflation.png"))
