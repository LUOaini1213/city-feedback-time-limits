"""Draw docs/waiting_and_fixed.png from the results files."""
from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INK, SOFT, LINE = "#191919", "#666666", "#c2c2c2"
BLUES = ["#1757ac", "#338ced", "#84b9f3"]
OPEN, FIXED = "#f47230", "#008a17"


def read(name):
    with open(ROOT / "results" / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main() -> None:
    topics_only = {r["topic"] for r in read("waiting_by_topic.csv")} - {"All topics"}
    waiting = {r["topic"]: r for r in read("calendar_days.csv") if r["topic"] in topics_only}
    fixed = {r["topic"]: float(r["share"]) for r in read("closing_notes.csv")
             if r["state"] == "timed" and r["kind"] == "Says the problem was fixed"}
    topics = sorted(waiting, key=lambda t: float(waiting[t]["share_within_10_days"]))

    plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 11, "text.color": INK})
    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 5.0), sharey=True, gridspec_kw={"width_ratios": [2.5, 1], "wspace": 0.09})
    names = ["Within 10 days", "11 to 30 days", "Later", "No closing date"]
    y = range(len(topics))
    start = [0.0] * len(topics)
    for k, (name, color) in enumerate(zip(names, [*BLUES, OPEN])):
        sizes = []
        for t in topics:
            w = {c: int(waiting[t][c]) for c in ("counted", "within_10_days", "within_30_days", "no_closing_date")}
            part = [w["within_10_days"], w["within_30_days"] - w["within_10_days"],
                    w["counted"] - w["no_closing_date"] - w["within_30_days"], w["no_closing_date"]][k]
            sizes.append(100 * part / w["counted"])
        left.barh(y, sizes, left=start, height=0.56, color=color, edgecolor="white", linewidth=1.6, label=name)
        if k == 0:
            for i, s in enumerate(sizes):
                left.text(1.5, i, f"{s:.0f}%", va="center", color="white", fontweight="bold")
        start = [a + b for a, b in zip(start, sizes)]
    # the tenth day stands out for street lights only
    i, lights = topics.index("Street lights"), waiting["Street lights"]
    end, tenth = float(lights["share_within_10_days"]), float(lights["share_on_day_10"])
    left.plot([end - tenth] * 2, [i - 0.28, i + 0.28], color="white", linewidth=1.2, linestyle=(0, (3, 2)))
    left.text(end - tenth / 2, i, f"{tenth:.0f}% on the tenth day", va="center", ha="center", color="white", fontsize=10.5)
    left.set_yticks(list(y), topics)
    left.set_xlim(0, 100)
    left.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    left.legend(loc="upper left", bbox_to_anchor=(-0.012, 1.13), ncol=4, frameon=False, fontsize=10,
                handlelength=1.0, handleheight=1.0, columnspacing=1.3, handletextpad=0.5)
    left.set_title("How long until the request was closed", loc="left", fontsize=12, fontweight="bold", pad=36)

    values = [fixed.get(t, 0.0) for t in topics]
    right.barh(y, values, height=0.56, color=FIXED)
    for i, (t, v) in enumerate(zip(topics, values)):
        text = f"{v:.1f}%" if t in fixed else "Not known: the note\nonly points to a website"
        right.text(v + 1.5, i, text, va="center", color=INK if t in fixed else SOFT, fontsize=11 if t in fixed else 9.5)
    right.set_xlim(0, 100)
    right.set_xticks([])
    right.set_title("Closing note says it was fixed", loc="left", fontsize=12, fontweight="bold", pad=36)

    for ax in (left, right):
        ax.tick_params(length=0, colors=SOFT)
        for side in ("top", "right", "bottom"):
            ax.spines[side].set_visible(False)
        ax.spines["left"].set_color(LINE)
    left.tick_params(axis="y", colors=INK, labelsize=11.5)
    fig.text(0.012, 0.012, "Requests to New York City's Department of Transportation opened July 2025 to June 2026. "
             "Calendar days.\nSame-second and before-opening closings are left out. Source: NYC Open Data, fetched 25 December 2026.",
             fontsize=9, color=SOFT, va="bottom")
    fig.subplots_adjust(left=0.155, right=0.985, top=0.83, bottom=0.18)
    fig.savefig(ROOT / "docs" / "waiting_and_fixed.png", dpi=140, facecolor="white", metadata={"Software": None})


if __name__ == "__main__":
    main()
