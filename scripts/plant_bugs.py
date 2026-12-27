"""Plant bugs one by one in a copy of the code. The tests must fail for every one of them.

    python scripts/plant_bugs.py [workers] [words]     only bugs with these words in their name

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
CLEAN, DAYS, MATCH, WAIT, LIMIT, UNHAPPY, NOTES, OTHER, SUMMARY, RIDERS = (
    f"sql/{n}.sql" for n in ("01_clean", "02_days", "03_match", "04_waiting", "05_limits", "06_unhappy",
                             "07_closing_notes", "08_other_ways", "09_summary", "10_singapore"))

NEXT = "forecast/model.py"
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
    ("the last day of the limit counts as after the limit", MATCH, "WHEN d.days <= k.limit_days ", "WHEN d.days < k.limit_days "),
    ("requests are judged before the limit has passed", MATCH, "WHEN d.opened + k.limit_days >= a.last_day ", "WHEN d.opened + k.limit_days > a.last_day "),
    ("open requests are never after the limit", MATCH, "THEN 'still open after the limit'", "THEN 'too early to judge'"),
    ("open requests are left out of the total", WAIT, "pct(sum(n) FILTER (working_days <= 5),\n        sum(n) FILTER (state IN ('timed', 'no closing date')))", "pct(sum(n) FILTER (working_days <= 5),\n        sum(n) FILTER (state IN ('timed')))"),
    ("within 5 means fewer than 5", WAIT, "coalesce(sum(n) FILTER (working_days <= 5), 0)", "coalesce(sum(n) FILTER (working_days < 5), 0)"),
    ("within 14 means calendar days", WAIT, "pct(sum(n) FILTER (working_days <= 14)", "pct(sum(n) FILTER (days <= 14)"),
    ("rows are counted, not requests", WAIT, "sum(n)                                                               AS requests", "count(*)                                                             AS requests"),
    ("the typical time leaves out open requests", WAIT, "WHERE state IN ('timed', 'no closing date') GROUP BY ALL\n)", "WHERE state = 'timed' GROUP BY ALL\n)"),
    ("the month is the month of closing", WAIT, "strftime(opened, '%Y-%m')", "strftime(coalesce(closed, opened), '%Y-%m')"),
    ("a topic without countable requests disappears", WAIT, "w LEFT JOIN closed_after('by_topic_in')", "w JOIN closed_after('by_topic_in')"),
    ("the table after the limit leaves out open requests", LIMIT, "WHERE verdict IN ('within the limit', 'closed after the limit', 'still open after the limit')\nGROUP BY ALL", "WHERE verdict IN ('within the limit', 'closed after the limit')\nGROUP BY ALL"),
    ("small kinds are ranked", LIMIT, "HAVING sum(n) >= 100\nORDER BY after_limit DESC", "HAVING sum(n) >= 10\nORDER BY after_limit DESC"),
    ("reasons are shares of all topics together", UNHAPPY, "OVER (PARTITION BY topic)", "OVER ()"),
    ("neutral people count as unhappy", UNHAPPY, "FILTER (s.unhappy), sum(s.n))", "FILTER (s.unhappy OR s.answer = 'Neutral'), sum(s.n))"),
    ("the last matching kind of note wins", NOTES, "arg_min(k.kind", "arg_max(k.kind"),
    ("notes of same-second closings are mixed in", NOTES, "OVER (PARTITION BY state, topic)", "OVER (PARTITION BY topic)"),
    ("the test without holidays still uses them", OTHER, "pct(sum(n) FILTER (weekdays <= 5),", "pct(sum(n) FILTER (working_days <= 5),"),
    ("'not fixed' forgets the people who ask to reopen", SUMMARY, "reason IN ('Not fixed', 'Not fixed, please reopen')", "reason IN ('Not fixed')"),
    ("same-second closings are shown as quick on the dashboard", SUMMARY, "            WHEN state = 'same second'          THEN '5 Apart: closed in the same second'\n", ""),
    ("ten calendar days are counted as working days", WAIT, "SELECT topic AS name, state, days, n FROM judged_all", "SELECT topic AS name, state, working_days AS days, n FROM judged_all"),
    ("the tenth day is not within ten days", WAIT, "pct(sum(n) FILTER (days <= 10), sum(n)) ", "pct(sum(n) FILTER (days < 10), sum(n)) "),
    ("open requests are left out of the calendar days", WAIT, "FROM by_name_in\nWHERE state IN ('timed', 'no closing date')", "FROM by_name_in\nWHERE state IN ('timed')"),
    ("open requests are left in where they should be out", WAIT, "sum(n) FILTER (state = 'timed')) AS share_within_30_days_if_open_left_out", "sum(n)) AS share_within_30_days_if_open_left_out"),
    ("not within ten days forgets open requests", WAIT, "FILTER (coalesce(days, 99999) > 10)", "FILTER (days > 10)"),
    ("all road requests are taken for potholes", WAIT, "problem = 'Street Condition' AND detail = 'Pothole'", "problem = 'Street Condition'"),
    ("all street light requests are taken for dark lights", WAIT, "problem = 'Street Light Condition' AND detail = 'Street Light Out'", "problem = 'Street Light Condition'"),
    ("every topic counts as a road request in March", WAIT, "WHERE t.topic = 'Road condition'\n", ""),
    ("weekend closings on the tenth day are shares of all days", WAIT, "pct(sum(n) FILTER (on_day_10 AND weekend), sum(n) FILTER (on_day_10))", "pct(sum(n) FILTER (on_day_10 AND weekend), sum(n))"),
    ("the full hour is counted on all days", WAIT, "pct(sum(n) FILTER (on_day_10 AND same_hour), ", "pct(sum(n) FILTER (same_hour), "),
    ("the study year of the tenth day starts too early", WAIT, "BETWEEN DATE '2025-07-01' AND DATE '2026-06-01'", "BETWEEN DATE '2024-06-01' AND DATE '2026-06-01'"),
    ("closed on the city's last day counts as too late", LIMIT, "pct(sum(b.n) FILTER (b.days <= CAST", "pct(sum(b.n) FILTER (b.days < CAST"),
    ("the city's own times leave out open requests", LIMIT, "b.name = c.kind AND b.state IN ('timed', 'no closing date')", "b.name = c.kind AND b.state = 'timed'"),
    ("potholes on bridges count as outside the survey", UNHAPPY, "OR (label(problem) = 'street condition' AND label(detail) = 'pothole')", "OR (label(detail) = 'pothole')"),
    ("signals count as asked", UNHAPPY, "label(problem) IN ('street light condition', 'traffic signal condition')", "label(problem) IN ('street light condition')"),
    ("answers by closing note come from all years", NOTES, "BETWEEN DATE '2025-07-01' AND DATE '2026-06-01'", "BETWEEN DATE '2022-07-01' AND DATE '2026-06-01'"),
    ("answers by closing note include leaflets", NOTES, "\n  AND label(s.complaint_type) IN (SELECT label(problem) FROM cases);", ";"),
    ("only 'Strongly Disagree' counts as unhappy by closing note", NOTES, "s.overall_satisfaction IN ('Disagree', 'Strongly Disagree') AS unhappy", "s.overall_satisfaction IN ('Strongly Disagree') AS unhappy"),
    ("ten days on the dashboard are working days", SUMMARY, "WHEN days <= 10  ", "WHEN working_days <= 10  "),
    ("a wrong count of March 2026 is not noticed", "run.py", "WHERE year = 2026) IS DISTINCT FROM ", "WHERE year = 2026) IS NULL AND 1 = "),
    ("answers about signals do not stop the run", "run.py", "AND answers > 0", "AND answers < 0"),
    ("wrong totals of street light closings are not noticed", "run.py", "EXCEPT SELECT month_opened, on_day_10, sum(n) FROM light_closings GROUP BY ALL", "EXCEPT SELECT month_opened, on_day_10, sum(n) FROM light_closings GROUP BY ALL LIMIT 0"),
    ("the fetch looks for the ninth day", "scripts/fetch.py", "=10,'day 10'", "=9,'day 10'"),
    ("the checks are not run", "run.py", "    if failed:\n", "    if False:\n"),
    ("a holiday is missing", "reference/holidays.csv", "2025-11-04,Election Day\n", ""),
    ("the observed holiday is on the wrong day", "reference/holidays.csv", "2026-07-03,", "2026-07-06,"),
    ("the number check accepts wrong numbers", "scripts/check_numbers.py", "        if number != right:\n", "        if False:\n"),
    ("the number check overlooks numbers without a source", "scripts/check_numbers.py", 'if re.search(r"\\d", line):', "if False:"),
    ("riders at one time of day count as all riders", RIDERS, "WHERE nullif(time_period, '') IS NULL\n  AND", "WHERE"),
    ("riders of one type of bus count as all riders", RIDERS, "\n  AND nullif(bus_type, '') IS NULL;", ";"),
    ("only September counts for New York", RIDERS, "(a.satisfied + b.satisfied) / 2 ", "b.satisfied "),
    ("August is read from September", RIDERS, "a.month = DATE '2025-08-01'", "a.month = DATE '2025-09-01'"),
    ("the wrong months are read", RIDERS, "IN (DATE '2025-08-01', DATE '2025-09-01')", "IN (DATE '2025-07-01', DATE '2025-08-01', DATE '2025-09-01')"),
    ("only very satisfied riders count as satisfied", RIDERS, "FILTER (score_grain IN ('Satisfied', 'Very Satisfied',", "FILTER (score_grain IN ('Very Satisfied',"),
    ("bus and train items with one name are mixed", RIDERS, "ON a.ride = i.ride AND a.measure", "ON a.measure"),
    ("the gap is turned round", RIDERS, "round(singapore - new_york, 1) ", "round(new_york - singapore, 1) "),
    ("place 1 is the highest share", RIDERS, "ORDER BY new_york)  END", "ORDER BY new_york DESC)  END"),
    ("both cities get the places of Singapore", RIDERS, "ORDER BY new_york)  END", "ORDER BY singapore)  END"),
    ("safety gets a place", RIDERS, "CASE WHEN use = 'match' THEN rank() OVER (PARTITION BY ride, use ORDER BY singapore) END", "rank() OVER (PARTITION BY ride ORDER BY singapore)"),
    ("safety stands in the pairs", RIDERS, "    WHERE a.use = 'match'\n", ""),
    ("exactly 3 points in New York are too close", RIDERS, "abs(new_york_difference) < 3", "abs(new_york_difference) <= 3"),
    ("small differences in Singapore are read", RIDERS, "abs(singapore_difference) < 3", "abs(singapore_difference) < 1"),
    ("months that disagree are read", RIDERS, " OR august_difference * september_difference <= 0", ""),
    ("the less happy item is the happier one", RIDERS, "WHEN new_york_difference > 0 THEN first_item ELSE second_item", "WHEN new_york_difference > 0 THEN second_item ELSE first_item"),
    ("the other order is called the same", RIDERS, "WHEN less_happy_in_singapore = less_happy_in_new_york THEN", "WHEN true THEN"),
    ("other words for a Singapore item are accepted", RIDERS, " AND s.singapore_words = i.singapore_words", ""),
    ("the 5 day share stands beside the 14 day figure", RIDERS, "WHEN 'share_within_14' THEN w.share_within_14", "WHEN 'share_within_14' THEN w.share_within_5"),
    ("only the two months are looked at for the order in all months", RIDERS, "JOIN pulse_all_months lm", "JOIN pulse lm"),
    ("months in the other order are counted", RIDERS, "FILTER (hm.satisfied > lm.satisfied)", "FILTER (true)"),
    ("every month counts as 3 points apart", RIDERS, "hm.satisfied - lm.satisfied >= 3", "hm.satisfied - lm.satisfied >= 0"),
    ("the wishes of all months are mixed", RIDERS, "category = 'Improvements' AND month IN (SELECT month FROM pulse)", "category = 'Improvements'"),
    ("the wishes are ranked from below", RIDERS, "ORDER BY avg(score) DESC", "ORDER BY avg(score)"),
    ("a wish missing in one month is not noticed", "run.py", "HAVING count(*) <> 2 OR count(DISTINCT month) <> 2\",\n    \"an item", "HAVING false\",\n    \"an item"),
    ("a comparable figure also stands in the other table", "scripts/check_numbers.py", ' and not r["new_york_share"]:', ":"),
    ("two readings that differ do not stop the run", "run.py", "satisfied_first_reading IS DISTINCT FROM satisfied_second_reading", "satisfied_first_reading IS DISTINCT FROM satisfied_first_reading"),
    ("a bar of another length is not noticed", "run.py", "CAST(satisfied_first_reading AS DOUBLE)) > 3", "CAST(satisfied_first_reading AS DOUBLE)) > 30"),
    ("a missing band is not noticed", "run.py", "OR min(p.bands) <> 4 OR max(p.bands) <> 4 \"\n        \"OR min(p.all_bands) < 99.9 OR max(p.all_bands) > 100.1\"", "\""),
    ("a Singapore figure is mistyped", "reference/singapore_riders.csv", "Crowd level on the train,68,68,", "Crowd level on the train,86,86,"),
    ("a feedback figure is mistyped", "reference/singapore_feedback.csv", "more than 93%,93,", "more than 93%,39,"),
    ("sites that forbid links are linked", "scripts/check_numbers.py", 'if r["site_allows_links"] == "yes" else source', "if source else source"),
    ("the riders are fetched from the wrong site", "scripts/fetch.py", 'get("5754-yujh", PULSE_QUERY, STATE_BASE)', 'get("5754-yujh", PULSE_QUERY)'),
    ("the fetch asks for nothing", "scripts/fetch.py", "created_date<'{end}T00:00:00'", "created_date<'{start}T00:00:00'"),
    ("forecast: learns from weeks that are not over", NEXT, "pd.Timedelta(weeks=ahead)]", "pd.Timedelta(weeks=0)]"),
    ("forecast: sees the week it should forecast", NEXT, '"last_week": w.iloc[t].to_numpy()', '"last_week": w.iloc[t + 1].to_numpy()'),
    ("forecast: weeks start on Sunday", NEXT, 'd.day.dt.dayofweek, unit="D"', '(d.day.dt.dayofweek + 1) % 7, unit="D"'),
    ("forecast: half weeks are kept", NEXT, "return w[whole]", "return w"),
    ("forecast: the alarm rings at four", NEXT, "g.above >= ALARM", "g.above >= ALARM - 1"),
    ("forecast: the season is half a year off", NEXT, "i = t + ahead - back", "i = t + ahead - back + 26"),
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
    bugs = [b for b in BUGS if len(sys.argv) < 3 or sys.argv[2] in b[0]]
    if try_bug(("no bug", "", "", ""))[1] != "MISSED":
        print("The tests fail without any bug. Nothing can be learned from planting some.")
        return 1
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(try_bug, bugs))
    for name, outcome in results:
        print(f"{outcome:75s} {name}" if outcome.startswith("caught") else f"*** {outcome}: {name}")
    bad = [r for r in results if not r[1].startswith("caught")]
    print(f"{len(bugs)} bugs planted, {len(bugs) - len(bad)} caught")
    return 1 if bad or not bugs else 0


if __name__ == "__main__":
    raise SystemExit(main())
