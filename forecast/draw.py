"""Draw docs/next_week.png: road condition in the whole city, 2026, against the forecast made four weeks before."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INK, SOFT, LINE, BLUE, ORANGE = "#191919", "#666666", "#c2c2c2", "#1757ac", "#f47230"


def main() -> None:
    r = pd.read_csv(ROOT / "results" / "forecast_4w.csv", parse_dates=["week"])
    g = r[r.topic == "Road condition"].groupby("week")[["actual", "model"]].sum()
    alarms = pd.read_csv(ROOT / "results" / "forecast_weeks_1w.csv", parse_dates=["week"]).query("alarm").week
    plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 11, "text.color": INK})
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.plot(g.index, g.actual, color=ORANGE, lw=2)
    ax.plot(g.index, g.model, color=BLUE, lw=2)
    top = g.actual.max()
    ax.scatter(alarms, [top * 1.09] * len(alarms), marker="v", s=46, color=INK, clip_on=False)
    ax.annotate("weeks with an alarm", (alarms.max(), top * 1.09), xytext=(10, -4), textcoords="offset points", color=INK)
    peak, late = g.actual.idxmax(), g.model.idxmax()
    ax.annotate("requests that came", (peak, top), xytext=(12, -6), textcoords="offset points", color=INK)
    ax.annotate("forecast four weeks before", (late, g.model[late]), xytext=(10, 2), textcoords="offset points", color=INK)
    ax.set_ylim(0, top * 1.16)
    ax.set_title("Requests about road condition per week, New York City, 2026", loc="left", fontsize=13)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:,.0f}")
    ax.grid(axis="y", color=LINE, lw=0.6)
    ax.tick_params(colors=SOFT, length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(LINE)
    fig.tight_layout()
    fig.savefig(ROOT / "docs" / "next_week.png", dpi=130, metadata={"Software": None})


if __name__ == "__main__":
    main()
