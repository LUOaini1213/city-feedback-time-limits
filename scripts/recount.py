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


rows = [r for f in sorted(RAW.glob("cases_*.csv")) for r in read(f)]
last = max(date.fromisoformat(r["closed"][:10]) for r in rows if r["closed"])
c = Counter()
for r in rows:
    n, topic = int(r["n"]), topics[r["complaint_type"]]
    opened = date.fromisoformat(r["opened"][:10])
    closed = date.fromisoformat(r["closed"][:10]) if r["closed"] else None
    limit = limits.get((clean(r["complaint_type"]), clean(r["descriptor"]), clean(r["descriptor_2"])))
    for t in (topic, "All topics"):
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
        if limit is None:
            c[t, "no_published_limit"] += n
        elif opened + timedelta(days=limit) >= last:
            c[t, "too_early_to_judge"] += n
        else:
            c[t, "judged"] += n
            c[t, "in_time"] += n * (closed is not None and (closed - opened).days <= limit)

compared = wrong = 0
for file, columns in (("waiting_by_topic.csv", ["requests", "closed_same_second", "closed_before_opened", "counted",
                                                "no_closing_date", "within_5", "within_14"]),
                      ("limits_by_topic.csv", ["no_published_limit", "too_early_to_judge", "judged", "in_time"])):
    for row in read(RES / file):
        for col in columns:
            compared += 1
            if int(row[col] or 0) != c[row["topic"], col]:
                wrong += 1
                print("differs:", file, row["topic"], col, row[col], c[row["topic"], col])
print(f"{compared} totals compared, {wrong} differ")
sys.exit(1 if wrong else 0)
