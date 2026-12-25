"""Load the raw files, run the SQL files in order, check the totals, write the results.

    python run.py        needs data/raw (see scripts/fetch.py)

Nothing in results/ or in tableau/city_feedback.csv is written by hand.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
REFERENCE = ROOT / "reference"
SQL = ROOT / "sql"
RESULTS = ROOT / "results"
TABLEAU = ROOT / "tableau"

RAW_FILES = {
    "raw_cases": "cases_*.csv",
    "raw_limits": "sla.csv",
    "raw_survey": "satisfaction.csv",
    "raw_notes": "closing_notes.csv",
    "raw_survey_notes": "survey_notes.csv",
    "raw_march": "march_by_year.csv",
    "raw_light_closings": "light_closings.csv",
    "raw_pulse": "mta_pulse.csv",
}
REFERENCE_FILES = {
    "raw_holidays": "holidays.csv",
    "raw_topics": "topics.csv",
    "raw_look_alikes": "look_alikes.csv",
    "raw_reasons": "reasons.csv",
    "raw_note_kinds": "note_kinds.csv",
    "raw_city_own_times": "city_own_times.csv",
    "raw_rider_items": "rider_items.csv",
    "raw_singapore_riders": "singapore_riders.csv",
    "raw_singapore_feedback": "singapore_feedback.csv",
}


def load(con: duckdb.DuckDBPyConnection, folder: Path, files: dict[str, str]) -> None:
    """Every column arrives as text. The SQL files do the typing."""
    for table, pattern in files.items():
        con.execute(
            f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM read_csv(?, header=true, all_varchar=true, "
            "delim=',', quote='\"', escape='\"')",
            [(folder / pattern).as_posix()],
        )


def run_sql(con: duckdb.DuckDBPyConnection, upto: str = "99") -> None:
    for file in sorted(SQL.glob("*.sql")):
        if file.name[:2] <= upto:
            con.execute(file.read_text(encoding="utf-8"))


# Each check is a query that must return no rows.
CHECKS = {
    "the same group appears twice in the raw cases":
        "SELECT * EXCLUDE (n) FROM raw_cases GROUP BY ALL HAVING count(*) > 1",
    "unknown word in the clock column":
        "SELECT DISTINCT clock FROM raw_cases WHERE clock NOT IN ('normal', 'same second', 'before')",
    "a problem name is missing in reference/topics.csv":
        "SELECT problem FROM cases WHERE topic IS NULL UNION SELECT problem FROM survey_read WHERE topic IS NULL "
        "UNION SELECT note FROM notes WHERE topic IS NULL",
    "a reason is missing in reference/reasons.csv":
        "SELECT answer FROM survey_read WHERE unhappy AND reason IS NULL",
    "unknown survey answer":
        "SELECT answer FROM survey_read WHERE answer IS NULL OR answer NOT IN "
        "('Strongly Disagree', 'Disagree', 'Neutral', 'Agree', 'Strongly Agree')",
    "a time limit is not a number of days":
        "SELECT problem FROM limits WHERE limit_days IS NULL",
    "two different limits for the same labels":
        "SELECT problem FROM limits WHERE different_limits > 1",
    "a look-alike label points to a limit that does not exist":
        "SELECT la.problem FROM raw_look_alikes la LEFT JOIN limits l ON l.problem = label(la.limit_problem) "
        "AND l.detail = label(la.limit_detail) AND l.extra = label(la.limit_extra) WHERE l.problem IS NULL",
    "a year in the data has no public holidays in reference/holidays.csv":
        "SELECT DISTINCT year(d) FROM (SELECT opened AS d FROM cases UNION ALL SELECT closed FROM cases WHERE state = 'timed') "
        "WHERE year(d) NOT IN (SELECT year(CAST(day AS DATE)) FROM raw_holidays)",
    "requests were lost or doubled on the way":
        "SELECT 1 WHERE (SELECT sum(CAST(n AS BIGINT)) FROM raw_cases) IS DISTINCT FROM (SELECT sum(n) FROM judged) "
        "OR (SELECT sum(requests) FROM out_waiting_by_topic WHERE topic <> 'All topics') "
        "   IS DISTINCT FROM (SELECT requests FROM out_waiting_by_topic WHERE topic = 'All topics') "
        "OR (SELECT sum(total) FROM dashboard WHERE part = '1 Waiting') IS DISTINCT FROM (SELECT sum(n) FROM cases)",
    "the closing notes and the cases do not have the same totals":
        "SELECT * FROM (SELECT topic, state, sum(n) FROM cases GROUP BY ALL) EXCEPT "
        "SELECT * FROM (SELECT topic, state, sum(n) FROM notes GROUP BY ALL)",
    "the survey answers with closing notes and the survey answers do not have the same totals":
        "(SELECT topic, answer, sum(n) FROM survey GROUP BY ALL EXCEPT SELECT topic, answer, sum(n) FROM survey_notes GROUP BY ALL) "
        "UNION ALL "
        "(SELECT topic, answer, sum(n) FROM survey_notes GROUP BY ALL EXCEPT SELECT topic, answer, sum(n) FROM survey GROUP BY ALL)",
    "the survey has answers about a kind that is said to be outside it":
        "SELECT kinds FROM out_who_is_asked WHERE kinds LIKE 'Not connected%' AND answers > 0",
    "the count of March 2026 by year is not the count in the cases":
        "SELECT 1 WHERE (SELECT sum(requests) FROM out_road_requests_in_march WHERE year = 2026) IS DISTINCT FROM "
        "(SELECT sum(n) FROM cases WHERE topic = 'Road condition' AND opened BETWEEN DATE '2026-03-01' AND DATE '2026-03-31')",
    "the street light closings and the cases do not have the same totals":
        "SELECT date_trunc('month', opened)::DATE, days = 10, sum(n) FROM case_days WHERE topic = 'Street lights' AND state = 'timed' "
        "GROUP BY ALL EXCEPT SELECT month_opened, on_day_10, sum(n) FROM light_closings GROUP BY ALL",
    "a New York survey item does not have four bands in both months, or they do not add up to 100":
        "SELECT i.item FROM raw_rider_items i LEFT JOIN pulse p ON p.ride = i.ride AND p.measure = i.new_york_measure "
        "GROUP BY i.ride, i.item HAVING count(p.month) <> 2 OR count(DISTINCT p.month) <> 2 OR min(p.bands) <> 4 OR max(p.bands) <> 4 "
        "OR min(p.all_bands) < 99.9 OR max(p.all_bands) > 100.1",
    "a New York wish is missing in one of the two months, or stands there twice":
        "SELECT score_grain FROM pulse_rows WHERE category = 'Improvements' AND month IN (SELECT month FROM pulse) "
        "GROUP BY ride, score_grain HAVING count(*) <> 2 OR count(DISTINCT month) <> 2",
    "an item in reference/rider_items.csv has no Singapore figure under the same words":
        "SELECT item FROM riders WHERE singapore IS NULL",
    "an item stands twice in a list of survey items":
        "SELECT ride, item FROM raw_rider_items GROUP BY ALL HAVING count(*) > 1 UNION ALL "
        "SELECT ride, item FROM raw_singapore_riders GROUP BY ALL HAVING count(*) > 1",
    "the two readings of a Singapore figure differ, or the bar in the picture has another length":
        "SELECT item FROM raw_singapore_riders WHERE satisfied_first_reading IS DISTINCT FROM satisfied_second_reading "
        "OR satisfied_measured_bar IS NULL OR abs(CAST(satisfied_measured_bar AS DOUBLE) - CAST(satisfied_first_reading AS DOUBLE)) > 3",
    "a published Singapore figure has no source, date or address":
        "SELECT what FROM raw_singapore_feedback WHERE nullif(source, '') IS NULL OR TRY_CAST(source_date AS DATE) IS NULL "
        "OR address NOT LIKE 'https://%'",
}


def failed_checks(con: duckdb.DuckDBPyConnection) -> list[str]:
    return [name for name, query in CHECKS.items() if con.execute(query).fetchone() is not None]


def build(con: duckdb.DuckDBPyConnection) -> None:
    """Everything after loading: SQL, then checks."""
    run_sql(con)
    failed = failed_checks(con)
    if failed:
        raise ValueError("checks failed: " + "; ".join(failed))


def write_table(con: duckdb.DuckDBPyConnection, table: str, path: Path) -> None:
    result = con.execute(f"SELECT * FROM {table}")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow([d[0] for d in result.description])
        w.writerows([["" if v is None else v for v in row] for row in result.fetchall()])


def write_results(con: duckdb.DuckDBPyConnection, results: Path = RESULTS, tableau: Path = TABLEAU) -> None:
    results.mkdir(exist_ok=True)
    tables = con.execute("SELECT table_name FROM duckdb_tables() WHERE table_name LIKE 'out\\_%' ESCAPE '\\' ORDER BY 1")
    for (table,) in tables.fetchall():
        write_table(con, table, results / f"{table[4:]}.csv")
    numbers = {k: int(v) if v is not None and float(v).is_integer() else v for k, v in con.execute("FROM summary").fetchall()}
    last_day = con.execute("SELECT last_day FROM as_of").fetchone()[0]
    numbers["last_closing_day"] = last_day.isoformat()
    (results / "summary.json").write_text(json.dumps(numbers, indent=2) + "\n", encoding="utf-8", newline="\n")
    write_table(con, "dashboard", tableau / "city_feedback.csv")


def main() -> int:
    if not list(RAW.glob("cases_*.csv")):
        print("data/raw is empty. Run: python scripts/fetch.py", file=sys.stderr)
        return 1
    con = duckdb.connect()
    con.execute("SET threads = 2")
    load(con, RAW, RAW_FILES)
    load(con, REFERENCE, REFERENCE_FILES)
    build(con)
    write_results(con)
    print(f"all {len(CHECKS)} checks passed; results written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
