"""Fetch how many requests New York City's transport department got per day, borough and
kind, from 2020 on. Counts only, no single requests; the file stays out of git.

    python forecast/fetch.py [last day, YYYY-MM-DD]
"""
from __future__ import annotations

import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
URL = "https://data.cityofnewyork.us/resource/erm2-nwe9.csv?"


def query(start: str, end: str) -> dict[str, str]:
    """Without requests closed in the second they were opened: mostly instant repeats (docs/method.md)."""
    return {
        "$select": "date_trunc_ymd(created_date) as day,complaint_type,borough,sum(case(closed_date=created_date,0,true,1)) as n",
        "$where": f"agency='DOT' and created_date>='{start}T00:00:00' and created_date<'{end}T00:00:00'",
        "$group": "day,complaint_type,borough", "$order": "day,complaint_type,borough", "$limit": "100000"}


def fetch(span: tuple[str, str]) -> bytes:
    with urllib.request.urlopen(URL + urllib.parse.urlencode(query(*span)), timeout=120) as r:
        return r.read()


def main(last: str = "2026-12-21") -> None:
    """`last` is the day after the last one taken, a Monday, so that the last week is whole."""
    spans = [(f"{y}-{a}", f"{y}-{b}" if b != "01-01" else f"{y + 1}-01-01") for y in range(2020, 2026) for a, b in (("01-01", "07-01"), ("07-01", "01-01"))]
    spans += [("2026-01-01", "2026-07-01"), ("2026-07-01", last)]
    with ThreadPoolExecutor(4) as ex:
        parts = list(ex.map(fetch, spans))
    rows = [line for p in parts for line in p.decode().splitlines()[1:]]
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / "daily_counts.csv").write_text("day,complaint_type,borough,n\n" + "\n".join(rows) + "\n", encoding="utf-8")
    print(len(rows), "rows")


if __name__ == "__main__":
    main(*sys.argv[1:])
