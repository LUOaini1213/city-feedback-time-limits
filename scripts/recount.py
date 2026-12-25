"""Count the main figures a second time, in plain Python without SQL, and compare with results/.

    python scripts/recount.py        needs data/raw
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW, REF, RES = ROOT / "data" / "raw", ROOT / "reference", ROOT / "results"


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


holidays = {date.fromisoformat(r["day"]) for r in read(REF / "holidays.csv")}
topics = {r["problem"]: r["topic"] for r in read(REF / "topics.csv")}


def clean(x):
    x = (x or "").strip().lower()
    return "" if x == "n/a" else x


limits = {}
for r in read(RAW / "sla.csv"):
    if r["agency"] == "Department of Transportation":
        limits[clean(r["problem"]), clean(r["problem_details"]), clean(r["additional_details"])] = int(r["sla_days"].split()[0])

cache = {}


def working_days(a: date, b: date) -> int:
    """Walk from the day after a to b and count the working days."""
    if (a, b) not in cache:
        cache[a, b] = sum(1 for i in range(1, (b - a).days + 1)
                          if (d := a + timedelta(days=i)).weekday() < 5 and d not in holidays)
    return cache[a, b]


note_kinds = sorted((int(r["step"]), r["words"].lower(), r["kind"]) for r in read(REF / "note_kinds.csv"))


def note_kind(note):
    return next((kind for _, words, kind in note_kinds if words in (note or "").lower()), "Other or unclear")


def not_connected(problem, detail):
    return problem in ("Street Light Condition", "Traffic Signal Condition") or (problem, detail) == ("Street Condition", "Pothole")


rows = [r for f in sorted(RAW.glob("cases_*.csv")) for r in read(f)]
last = max(date.fromisoformat(r["closed"][:10]) for r in rows if r["closed"])
c = Counter()
for r in rows:
    n, topic = int(r["n"]), topics[r["complaint_type"]]
    opened = date.fromisoformat(r["opened"][:10])
    closed = date.fromisoformat(r["closed"][:10]) if r["closed"] else None
    limit = limits.get((clean(r["complaint_type"]), clean(r["descriptor"]), clean(r["descriptor_2"])))
    c["asked", "no" if not_connected(r["complaint_type"], r["descriptor"]) else "yes"] += n
    if topic == "Road condition" and r["opened"][5:7] == "03":
        c["March", "2026"] += n
    names = [topic, "All topics"]
    if (r["complaint_type"], r["descriptor"]) == ("Street Condition", "Pothole"):
        names.append("Street potholes")
    for t in names:
        c[t, "requests"] += n
        if closed and r["clock"] != "normal":
            c[t, "closed_same_second" if r["clock"] == "same second" else "closed_before_opened"] += n
            continue
        c[t, "counted"] += n
        if closed is None:
            c[t, "no_closing_date"] += n
        else:
            w = working_days(opened, closed)
            c[t, "within_5"] += n * (w <= 5)
            c[t, "within_14"] += n * (w <= 14)
            c[t, "within_10_days"] += n * ((closed - opened).days <= 10)
            c[t, "within_30_days"] += n * ((closed - opened).days <= 30)
            c[t, "on_day_10"] += n * ((closed - opened).days == 10)
        if limit is None:
            c[t, "not_in_limits_table"] += n
        elif opened + timedelta(days=limit) >= last:
            c[t, "too_early_to_judge"] += n
        else:
            c[t, "judged"] += n
            c[t, "within_limit"] += n * (closed is not None and (closed - opened).days <= limit)

asked_about = {r["complaint_type"] for r in rows}
for r in read(RAW / "survey_notes.csv"):
    if "2025-07" <= f"{r['year']}-{int(r['month']):02d}" <= "2026-06" and r["complaint_type"] in asked_about:
        for t in (topics[r["complaint_type"]], "All topics"):
            c[t + " / " + note_kind(r["note"]), "answers"] += int(r["n"])
            c[t + " / " + note_kind(r["note"]), "unhappy"] += int(r["n"]) * r["overall_satisfaction"].endswith("isagree")

compared = wrong = 0


def compare(where, ours, theirs):
    global compared, wrong
    compared += 1
    if ours != theirs:
        wrong += 1
        print("differs:", where, theirs, ours)


for file, columns in (("waiting_by_topic.csv", ["requests", "closed_same_second", "closed_before_opened", "counted",
                                                "no_closing_date", "within_5", "within_14"]),
                      ("calendar_days.csv", ["counted", "within_10_days", "within_30_days", "on_day_10"]),
                      ("limits_by_topic.csv", ["not_in_limits_table", "too_early_to_judge", "judged", "within_limit"])):
    for row in read(RES / file):
        if row["topic"] == "Dark street lights":
            continue
        for col in columns:
            compare(f"{file} {row['topic']} {col}", c[row["topic"], col], int(row[col] or 0))
for row in read(RES / "survey_by_note.csv"):
    for col in ("answers", "unhappy"):
        compare(f"survey_by_note.csv {row['topic']} {row['closing_note']} {col}",
                c[row["topic"] + " / " + row["closing_note"], col], int(row[col]))
for row in read(RES / "who_is_asked.csv"):
    compare("who_is_asked.csv", c["asked", "no" if row["kinds"].startswith("Not connected") else "yes"], int(row["requests"]))
compare("road_requests_in_march.csv", c["March", "2026"], next(int(r["requests"]) for r in read(RES / "road_requests_in_march.csv") if r["year"] == "2026"))

# Riders: here "satisfied" is 100 less the two lower bands, not the sum of the two upper ones.
lower = {}
for r in read(RAW / "mta_pulse.csv"):
    if not r["time_period"] and not r["bus_type"] and r["score_grain"] in ("Very Dissatisfied", "Dissatisfied", "Very Unsafe", "Unsafe"):
        key = (r["mode"].replace("Subway", "Train"), r["measure"], r["month"][:7])
        lower[key] = lower.get(key, 0) + float(r["score"])
measure = {(i["ride"], i["item"]): i["new_york_measure"] for i in read(REF / "rider_items.csv")}
typed = {(i["ride"], i["item"]): i["satisfied_second_reading"] for i in read(REF / "singapore_riders.csv")}
for row in read(RES / "riders.csv"):
    key = row["ride"], row["item"]
    august, september = (100 - lower[row["ride"], measure[key], month] for month in ("2025-08", "2025-09"))
    compare(f"riders.csv {key} Singapore", typed[key], row["singapore"])
    for col, ours in (("new_york_august", august), ("new_york_september", september), ("new_york", (august + september) / 2),
                      ("gap", int(typed[key]) - (august + september) / 2)):
        compare(f"riders.csv {key} {col}", abs(ours - float(row[col])) <= 0.051, True)

# The New York order in every published month, and what riders want improved.
want = {}
for r in read(RAW / "mta_pulse.csv"):
    if not r["time_period"] and not r["bus_type"] and r["category"] == "Improvements" and r["month"][:7] in ("2025-08", "2025-09"):
        want.setdefault((r["mode"].replace("Subway", "Train"), r["score_grain"]), []).append(float(r["score"]))
listed = read(RES / "new_york_wishes.csv")
compare("new_york_wishes.csv rows", len(want), len(listed))
for row in listed:
    ours = want[row["ride"], row["wish"]]
    compare(f"new_york_wishes.csv {row['ride']} {row['wish']}", len(ours) == 2 and abs(sum(ours) / 2 - float(row["share"])) <= 0.051, True)
for row in read(RES / "new_york_all_months.csv"):
    low, high = (measure[row["ride"], row[c]] for c in ("less_happy", "happier"))
    months = [m for ride, name, m in lower if (ride, name) == (row["ride"], low)]
    apart = [lower[row["ride"], low, m] - lower[row["ride"], high, m] for m in months]
    compare(f"new_york_all_months.csv {low} / {high}", [len(months), sum(a > 0 for a in apart), sum(a >= 3 for a in apart)],
            [int(row[c]) for c in ("months", "months_in_this_order", "months_3_points_apart")])
print(f"{compared} totals compared, {wrong} differ")
sys.exit(1 if wrong else 0)
