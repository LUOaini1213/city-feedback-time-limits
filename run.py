"""Load the raw files, run the SQL files in order, write the results.

    python run.py            all steps, needs data/raw (see scripts/fetch.py)
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
REFERENCE = ROOT / "reference"
SQL = ROOT / "sql"
RESULTS = ROOT / "results"

RAW_FILES = {
    "raw_cases": "cases_*.csv",
    "raw_limits": "sla.csv",
    "raw_survey": "satisfaction.csv",
    "raw_notes": "closing_notes.csv",
}
REFERENCE_FILES = {
    "raw_holidays": "holidays.csv",
    "raw_topics": "topics.csv",
    "raw_look_alikes": "look_alikes.csv",
    "raw_reasons": "reasons.csv",
    "raw_note_kinds": "note_kinds.csv",
}


def load(con: duckdb.DuckDBPyConnection, folder: Path, files: dict[str, str]) -> None:
    """Every column arrives as text. The SQL files do the typing."""
    for table, pattern in files.items():
        path = (folder / pattern).as_posix()
        con.execute(
            f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM read_csv(?, header=true, all_varchar=true, quote='\"', escape='\"', delim=',')",
            [path],
        )


def run_sql(con: duckdb.DuckDBPyConnection, upto: str = "99") -> None:
    for file in sorted(SQL.glob("*.sql")):
        if file.name[:2] <= upto:
            con.execute(file.read_text(encoding="utf-8"))
