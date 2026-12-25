"""Plant bugs one by one in a copy of the code. The tests must fail for every one of them.

    python scripts/plant_bugs.py [workers]

A bug that no test notices is printed as MISSED and the script ends with an error.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEAN, DAYS, MATCH, WAIT, LIMIT, UNHAPPY, NOTES, OTHER, SUMMARY = (
    f"sql/{n}.sql" for n in ("01_clean", "02_days", "03_match", "04_waiting", "05_limits", "06_unhappy",
                             "07_closing_notes", "08_other_ways", "09_summary"))

BUGS = [
    # name, file, right text, wrong text
    ("Saturday counts as a working day", DAYS, "isodow(d.day) <= 5 AND h.day IS NULL THEN 1", "isodow(d.day) <= 6 AND h.day IS NULL THEN 1"),
    ("public holidays are ignored", DAYS, "isodow(d.day) <= 5 AND h.day IS NULL THEN 1", "isodow(d.day) <= 5 THEN 1"),
    ("the opening day counts as day 1", DAYS, "b.working_so_far - a.working_so_far END", "b.working_so_far - a.working_so_far + 1 END"),
    ("same-second requests get a time", DAYS, "CASE WHEN c.state = 'timed' THEN b.working_so_far", "CASE WHEN c.state <> 'no closing date' THEN b.working_so_far"),
    ("same-second requests are mixed with the timed ones", CLEAN, "WHEN r.clock = 'same second'      THEN 'same second'\n", ""),
    ("closed before opened is not noticed", CLEAN, "WHEN r.clock = 'before'\n          OR CAST", "WHEN CAST"),
    ("an empty closing date counts as closed", CLEAN, "WHEN nullif(r.closed, '') IS NULL THEN 'no closing date'", "WHEN r.closed = '' THEN 'no closing date'"),
    ("N/A is not the same as empty", CLEAN, "OR upper(trim(x)) = 'N/A' THEN ''", "THEN ''"),
    ("capital letters matter in labels", CLEAN, "ELSE lower(trim(x)) END;", "ELSE trim(x) END;"),
    ("limits of all departments are used", CLEAN, "WHERE agency = 'Department of Transportation'\n", ""),
    ("the shorter of two limits is used", CLEAN, "max(TRY_CAST(", "min(TRY_CAST("),
    ("limits in hours are read as days", CLEAN, r"\s+days?\s*$", r"\s+\w+\s*$"),
    ("the survey starts a month early", CLEAN, "BETWEEN DATE '2025-07-01'", "BETWEEN DATE '2025-06-01'"),
    ("the survey ends a month late", CLEAN, "AND DATE '2026-06-01'", "AND DATE '2026-07-01'"),
    ("survey answers on other departments are used", CLEAN, "WHERE s.agency = 'DOT'\n  AND", "WHERE"),
    ("only 'Strongly Disagree' counts as unhappy", CLEAN, "s.overall_satisfaction IN ('Disagree', 'Strongly Disagree') AS unhappy", "s.overall_satisfaction IN ('Strongly Disagree') AS unhappy"),
    ("answers about kinds that nobody requested are used", CLEAN, "\nWHERE label(problem) IN (SELECT label(problem) FROM cases);", ";"),
    ("the extra detail is not compared", MATCH, "AND m.detail = label(k.detail) AND m.extra = label(k.extra)", "AND m.detail = label(k.detail)"),
    ("look-alike labels are matched in the main figures", MATCH, "    m.limit_days,\n", "    coalesce(m.limit_days, lm.limit_days) AS limit_days,\n"),
    ("limits are read as working days", MATCH, "WHEN d.days <= k.limit_days ", "WHEN d.working_days <= k.limit_days "),
    ("the last day of the limit counts as late", MATCH, "WHEN d.days <= k.limit_days ", "WHEN d.days < k.limit_days "),
    ("requests are judged before the limit has passed", MATCH, "WHEN d.opened + k.limit_days >= a.last_day ", "WHEN d.opened + k.limit_days > a.last_day "),
    ("open requests are never late", MATCH, "THEN 'late, still open'", "THEN 'too early to judge'"),
    ("open requests are left out of the total", WAIT, "pct(sum(n) FILTER (working_days <= 5),\n        sum(n) FILTER (state IN ('timed', 'no closing date')))", "pct(sum(n) FILTER (working_days <= 5),\n        sum(n) FILTER (state IN ('timed')))"),
    ("within 5 means fewer than 5", WAIT, "coalesce(sum(n) FILTER (working_days <= 5), 0)", "coalesce(sum(n) FILTER (working_days < 5), 0)"),
    ("within 14 means calendar days", WAIT, "pct(sum(n) FILTER (working_days <= 14)", "pct(sum(n) FILTER (days <= 14)"),
    ("rows are counted, not requests", WAIT, "sum(n)                                                               AS requests", "count(*)                                                             AS requests"),
    ("the typical time leaves out open requests", WAIT, "WHERE state IN ('timed', 'no closing date') GROUP BY ALL\n)", "WHERE state = 'timed' GROUP BY ALL\n)"),
    ("the month is the month of closing", WAIT, "strftime(opened, '%Y-%m')", "strftime(coalesce(closed, opened), '%Y-%m')"),
    ("a topic without countable requests disappears", WAIT, "w LEFT JOIN closed_after('by_topic_in')", "w JOIN closed_after('by_topic_in')"),
    ("the table of late kinds leaves out open requests", LIMIT, "WHERE verdict IN ('in time', 'late, closed', 'late, still open')\nGROUP BY ALL", "WHERE verdict IN ('in time', 'late, closed')\nGROUP BY ALL"),
    ("small kinds are ranked", LIMIT, "HAVING sum(n) >= 100\nORDER BY late DESC", "HAVING sum(n) >= 10\nORDER BY late DESC"),
    ("reasons are shares of all topics together", UNHAPPY, "OVER (PARTITION BY topic)", "OVER ()"),
    ("neutral people count as unhappy", UNHAPPY, "FILTER (s.unhappy), sum(s.n))", "FILTER (s.unhappy OR s.answer = 'Neutral'), sum(s.n))"),
    ("the last matching kind of note wins", NOTES, "arg_min(k.kind", "arg_max(k.kind"),
    ("notes of same-second closings are mixed in", NOTES, "OVER (PARTITION BY state, topic)", "OVER (PARTITION BY topic)"),
    ("the test without holidays still uses them", OTHER, "pct(sum(n) FILTER (weekdays <= 5),", "pct(sum(n) FILTER (working_days <= 5),"),
    ("'not fixed' forgets the people who ask to reopen", SUMMARY, "reason IN ('Not fixed', 'Not fixed, please reopen')", "reason IN ('Not fixed')"),
    ("same-second closings are shown as quick on the dashboard", SUMMARY, "            WHEN state = 'same second'          THEN '5 Apart: closed in the same second'\n", ""),
    ("the checks are not run", "run.py", "    if failed:\n", "    if False:\n"),
    ("a holiday is missing", "reference/holidays.csv", "2025-11-04,Election Day\n", ""),
    ("the observed holiday is on the wrong day", "reference/holidays.csv", "2026-07-03,", "2026-07-06,"),
    ("the number check accepts wrong numbers", "scripts/check_numbers.py", "        if number != right:\n", "        if False:\n"),
    ("the number check overlooks numbers without a source", "scripts/check_numbers.py", 'if re.search(r"\\d", line):', "if False:"),
    ("the fetch asks for nothing", "scripts/fetch.py", "created_date<'{end}T00:00:00'", "created_date<'{start}T00:00:00'"),
]


def try_bug(bug: tuple[str, str, str, str]) -> tuple[str, str]:
    """Copy the code, change one place, run the tests. Without a change the tests must pass."""
    name, file, right, wrong = bug
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "copy"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "data", "__pycache__", ".venv", ".pytest_cache"))
        if file:
            path = copy / file
            text = path.read_text(encoding="utf-8")
            if text.count(right) != 1:
                return name, f"BROKEN: the text to change occurs {text.count(right)} times in {file}"
            path.write_text(text.replace(right, wrong), encoding="utf-8", newline="\n")
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
        done = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q"], cwd=copy, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        if done.returncode == 1:
            first = next((x for x in done.stdout.splitlines() if x.startswith("FAILED") or x.startswith("ERROR")), "")
            return name, "caught by " + first.split(" - ")[0].replace("FAILED ", "").replace("ERROR ", "")
        return name, "MISSED" if done.returncode == 0 else f"BROKEN: pytest ended with {done.returncode}"


def main() -> int:
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    if try_bug(("no bug", "", "", ""))[1] != "MISSED":
        print("The tests fail without any bug. Nothing can be learned from planting some.")
        return 1
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(try_bug, BUGS))
    for name, outcome in results:
        print(f"{outcome:75s} {name}" if outcome.startswith("caught") else f"*** {outcome}: {name}")
    bad = [r for r in results if not r[1].startswith("caught")]
    print(f"{len(BUGS)} bugs planted, {len(BUGS) - len(bad)} caught")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
