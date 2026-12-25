"""Fetch the data from the open data sites of New York City and New York State into data/raw.
The queries ask for counts, not for single requests.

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
STATE_BASE = "https://data.ny.gov/resource/{}.csv?"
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

# The same answers, with the closing note instead of the reason.
SURVEY_NOTES_QUERY = {
    "$select": "complaint_type,year,month,overall_satisfaction,resolution_description as note,count(*) as n",
    "$where": "agency='DOT'",
    "$group": "complaint_type,year,month,overall_satisfaction,note",
    "$limit": "200000",
}
MARCH_QUERY = {
    "$select": "date_extract_y(created_date) as year,complaint_type,count(*) as n",
    "$where": "agency='DOT' and date_extract_m(created_date)=3",
    "$group": "year,complaint_type",
    "$order": "year,complaint_type",
    "$limit": "5000",
}
# Closing times of street lights: on the tenth day or not, at a weekend or not, and whether the closing time is
# the full hour of the hour in which the request was opened.
LIGHTS_QUERY = {
    "$select": "date_trunc_ym(created_date) as month_opened,"
               "case(date_diff_d(date_trunc_ymd(closed_date),date_trunc_ymd(created_date))=10,'day 10',true,'other day') as closed_on,"
               "case(date_extract_mm(closed_date)=0 and date_extract_hh(closed_date)=date_extract_hh(created_date),'yes',true,'no') as same_hour,"
               "case(date_extract_dow(closed_date) in(0,6),'yes',true,'no') as weekend,count(*) as n",
    "$where": "agency='DOT' and complaint_type='Street Light Condition' and closed_date>created_date "
              "and created_date>='2024-01-01T00:00:00' and created_date<'2026-07-01T00:00:00'",
    "$group": "month_opened,closed_on,same_hour,weekend",
    "$order": "month_opened,closed_on,same_hour,weekend",
    "$limit": "5000",
}

# What bus and train riders say each month: shares only, for docs/singapore.md.
PULSE_QUERY = {"$order": ":id", "$limit": "50000"}


def next_month(month: str) -> str:
    y, m = map(int, month.split("-"))
    return f"{y + m // 12}-{m % 12 + 1:02d}"


def get(dataset: str, query: dict[str, str], base: str = BASE) -> bytes:
    url = base.format(dataset) + urllib.parse.urlencode(query)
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
    (RAW / "survey_notes.csv").write_bytes(get("5ijn-vbdv", SURVEY_NOTES_QUERY))
    (RAW / "march_by_year.csv").write_bytes(get("erm2-nwe9", MARCH_QUERY))
    (RAW / "light_closings.csv").write_bytes(get("erm2-nwe9", LIGHTS_QUERY))
    (RAW / "mta_pulse.csv").write_bytes(get("5754-yujh", PULSE_QUERY, STATE_BASE))
    (RAW / "fetched.txt").write_text(time.strftime("%Y-%m-%d\n"), encoding="utf-8")


if __name__ == "__main__":
    main()
