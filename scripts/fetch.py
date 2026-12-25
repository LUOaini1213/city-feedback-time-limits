"""Fetch the data from NYC Open Data into data/raw. The queries ask for counts, not for single requests.

    python scripts/fetch.py

The city changes past records every day, so a new copy gives slightly different figures.
"""
from __future__ import annotations

import time
import urllib.parse
import urllib.request
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
BASE = "https://data.cityofnewyork.us/resource/{}.csv?"
MONTHS = [f"{y}-{m:02d}" for y, m in [(2025, m) for m in range(7, 13)] + [(2026, m) for m in range(1, 7)]]

CLOCK = "case(closed_date=created_date,'same second',closed_date<created_date,'before',true,'normal')"


def cases_query(start: str, end: str) -> dict[str, str]:
    return {
        "$select": "date_trunc_ymd(created_date) as opened,date_trunc_ymd(closed_date) as closed,"
                   f"complaint_type,descriptor,descriptor_2,borough,status,{CLOCK} as clock,count(*) as n",
        "$where": f"agency='DOT' and created_date>='{start}T00:00:00' and created_date<'{end}T00:00:00'",
        "$group": "opened,closed,complaint_type,descriptor,descriptor_2,borough,status,clock",
        "$limit": "200000",
    }


NOTES_QUERY = {
    "$select": "complaint_type,case(closed_date is null,'open',closed_date=created_date,'same second',"
               "closed_date<created_date,'before',true,'normal') as clock,resolution_description as note,count(*) as n",
    "$where": "agency='DOT' and created_date>='2025-07-01T00:00:00' and created_date<'2026-07-01T00:00:00'",
    "$group": "complaint_type,clock,note",
    "$limit": "50000",
}
LIMITS_QUERY = {"$limit": "50000"}
SURVEY_QUERY = {
    "$select": "agency,complaint_type,descriptor,borough,year,month,overall_satisfaction,dissatisfaction_reason,count(*) as n",
    "$where": "agency='DOT'",
    "$group": "agency,complaint_type,descriptor,borough,year,month,overall_satisfaction,dissatisfaction_reason",
    "$limit": "200000",
}


def next_month(month: str) -> str:
    y, m = map(int, month.split("-"))
    return f"{y + m // 12}-{m % 12 + 1:02d}"


def get(dataset: str, query: dict[str, str]) -> bytes:
    url = BASE.format(dataset) + urllib.parse.urlencode(query)
    with urllib.request.urlopen(url, timeout=180) as reply:
        return reply.read()


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for month in MONTHS:
        (RAW / f"cases_{month}.csv").write_bytes(get("erm2-nwe9", cases_query(f"{month}-01", f"{next_month(month)}-01")))
        print(month)
        time.sleep(1)
    (RAW / "closing_notes.csv").write_bytes(get("erm2-nwe9", NOTES_QUERY))
    (RAW / "sla.csv").write_bytes(get("cs9t-e3x8", LIMITS_QUERY))
    (RAW / "satisfaction.csv").write_bytes(get("5ijn-vbdv", SURVEY_QUERY))
    (RAW / "fetched.txt").write_text(time.strftime("%Y-%m-%d\n"), encoding="utf-8")


if __name__ == "__main__":
    main()
