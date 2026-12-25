"""Build small made-up tables and run the real SQL files on them."""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run  # noqa: E402

SIGNAL = ("Traffic Signal Condition", "Controller", "N/A")
LIGHT = ("Street Light Condition", "Street Light Out", "N/A")
POTHOLE = ("Street Condition", "Pothole", None)
CAVE_IN = ("Street Condition", "Cave-in", "N/A")
SIDEWALK = ("Sidewalk Condition", "Sidewalk Collapsed", "N/A")

DOT = "Department of Transportation"
LIMITS = [(DOT, "Street Condition", "Cave-in", "N/A", "10 days"),
          (DOT, "Sidewalk Condition", "Sidewalk Collapsed", None, "3 days")]


def case(kind, opened, closed=None, n=1, clock="normal", status=None):
    """One group of n requests. Days are written as 2025-07-14."""
    stamp = "T00:00:00.000"
    return (opened + stamp, closed + stamp if closed else None, *kind, "QUEENS",
            status or ("Closed" if closed else "Open"), clock, str(n))


def answer(kind, year, month, satisfaction, reason=None, n=1, agency="DOT"):
    return (agency, kind[0], kind[1], "QUEENS", str(year), str(month), satisfaction, reason, str(n))


def _table(con, name, columns, rows):
    con.execute(f"CREATE TABLE {name} ({', '.join(c + ' VARCHAR' for c in columns)})")
    if rows:
        con.executemany(f"INSERT INTO {name} VALUES ({', '.join('?' * len(columns))})", rows)


def study(cases, limits=LIMITS, survey=(), notes=None, check=True):
    con = duckdb.connect()
    con.execute("SET threads = 1")
    run.load(con, run.REFERENCE, run.REFERENCE_FILES)
    # the look-alike list needs the city's full table; the tests bring their own
    con.execute("DELETE FROM raw_look_alikes")
    _table(con, "raw_cases", ["opened", "closed", "complaint_type", "descriptor", "descriptor_2", "borough",
                              "status", "clock", "n"], list(cases))
    _table(con, "raw_limits", ["agency", "problem", "problem_details", "additional_details", "sla_days"], list(limits))
    _table(con, "raw_survey", ["agency", "complaint_type", "descriptor", "borough", "year", "month",
                               "overall_satisfaction", "dissatisfaction_reason", "n"], list(survey))
    if notes is None:  # one neutral note per group, so that the totals agree
        notes = [(c[2], "open" if c[1] is None else c[7], "no note of interest", c[8]) for c in cases]
    _table(con, "raw_notes", ["complaint_type", "clock", "note", "n"], list(notes))
    if check:
        run.build(con)
    else:
        run.run_sql(con)
    return con


def rows(con, query):
    result = con.execute(query)
    names = [d[0] for d in result.description]
    return [dict(zip(names, r)) for r in result.fetchall()]


def one(con, query):
    found = rows(con, query)
    assert len(found) == 1, f"{len(found)} rows for: {query}"
    return found[0]
