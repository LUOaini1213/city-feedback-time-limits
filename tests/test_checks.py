"""The run must stop when the data are not what the rules expect."""
import csv
from datetime import date

import pytest
from helpers import CAVE_IN, LIGHT, POTHOLE, ROOT, SIGNAL, answer, case, light_closing, one, rows, run, study


def test_unknown_problem_stops_the_run():
    with pytest.raises(ValueError, match="topics.csv"):
        study([case(("New Problem", "x", "N/A"), "2025-07-14", "2025-07-15")])


def test_doubled_rows_stop_the_run():
    with pytest.raises(ValueError, match="twice"):
        study([case(LIGHT, "2025-07-14", "2025-07-15", n=1), case(LIGHT, "2025-07-14", "2025-07-15", n=2)])


def test_unknown_clock_word_stops_the_run():
    with pytest.raises(ValueError, match="clock"):
        study([case(LIGHT, "2025-07-14", "2025-07-15", clock="later")])


def test_a_year_without_holidays_stops_the_run():
    with pytest.raises(ValueError, match="public holidays"):
        study([case(LIGHT, "2025-07-14", "2027-01-15")])


def test_notes_and_cases_must_have_the_same_totals():
    with pytest.raises(ValueError, match="same totals"):
        study([case(LIGHT, "2025-07-14", "2025-07-15", n=5)], notes=[(LIGHT[0], "normal", "x", "4")])


def test_unknown_survey_answer_stops_the_run():
    with pytest.raises(ValueError, match="unknown survey answer"):
        study([case(LIGHT, "2025-07-14", "2025-07-15")], survey=[answer(CAVE_IN, 2025, 9, "Maybe")])


def test_survey_answers_with_notes_must_have_the_same_totals():
    cases, survey = [case(CAVE_IN, "2025-07-14", "2025-07-15")], [answer(CAVE_IN, 2025, 9, "Agree", n=5)]
    study(cases, survey=survey)
    for notes in ([(CAVE_IN[0], "2025", "9", "Agree", "x", "4")], [(CAVE_IN[0], "2025", "9", "Neutral", "x", "5")], []):
        with pytest.raises(ValueError, match="survey answers with closing notes"):
            study(cases, survey=survey, survey_notes=notes)


@pytest.mark.parametrize("kind", [LIGHT, SIGNAL, POTHOLE])
def test_an_answer_about_a_kind_outside_the_survey_stops_the_run(kind):
    cases = [case(k, "2025-07-14", "2025-07-15") for k in (LIGHT, SIGNAL, POTHOLE)]
    with pytest.raises(ValueError, match="said to be outside it"):
        study(cases, survey=[answer(kind, 2025, 9, "Agree")])


def test_march_must_agree_with_the_cases():
    cases = [case(CAVE_IN, "2026-03-31", "2026-04-15", n=5), case(CAVE_IN, "2026-04-01", "2026-04-15", n=7)]
    study(cases, march=[("2026", CAVE_IN[0], "5")])
    with pytest.raises(ValueError, match="March 2026"):
        study(cases, march=[("2026", CAVE_IN[0], "12")])


def test_street_light_closings_must_agree_with_the_cases():
    cases = [case(LIGHT, "2025-07-14", "2025-07-24", n=5)]
    study(cases, lights=[light_closing("2025-07", on_day_10=True, n=5)])
    for wrong in (light_closing("2025-07", on_day_10=True, n=4), light_closing("2025-07", on_day_10=False, n=5)):
        with pytest.raises(ValueError, match="street light closings"):
            study(cases, lights=[wrong])


def test_dashboard_table_keeps_every_request():
    con = study([
        case(LIGHT, "2025-07-14", "2025-07-24", n=1), case(LIGHT, "2025-07-14", "2025-08-13", n=1),
        case(LIGHT, "2025-07-14", "2025-07-25", n=1),  # day 11, but only 9 working days
        case(LIGHT, "2025-07-14", "2025-08-14", n=3), case(LIGHT, "2025-08-14", None, n=4),
        case(LIGHT, "2025-08-14", "2025-08-14", n=5, clock="same second"),
        case(LIGHT, "2025-08-14", "2025-08-01", n=6, clock="before"), case(CAVE_IN, "2025-07-14", None, n=7),
        case(SIGNAL, "2025-07-14", "2026-02-02", n=8)],
        survey=[answer(CAVE_IN, 2025, 9, "Disagree", "Other", n=9), answer(CAVE_IN, 2025, 9, "Agree", n=90)])
    waiting = {r["result"][0]: r["t"] for r in rows(con, "SELECT result, sum(total) AS t FROM dashboard "
                                                          "WHERE part = '1 Waiting' AND topic = 'Street lights' GROUP BY 1")}
    assert waiting == {"1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6}
    limit = {r["result"]: r["t"] for r in rows(con, "SELECT result, sum(total) AS t FROM dashboard WHERE part = '2 Time limit' GROUP BY 1")}
    assert limit == {"3 Not in the limits table": 18, "2 After the limit": 7}
    months = {str(r["month"]) for r in rows(con, "SELECT month FROM dashboard WHERE part = '1 Waiting'")}
    assert months == {"2025-07-01", "2025-08-01"}
    assert rows(con, "SELECT month::VARCHAR AS month, topic, result, total FROM dashboard WHERE part = '4 Why unhappy'") == [
        {"month": "2025-09-01", "topic": "Road condition", "result": "Other", "total": 9}]


def test_written_files(tmp_path):
    con = study([case(LIGHT, "2025-07-14", "2025-07-15", n=3), case(LIGHT, "2025-07-14", None, n=1)])
    (tmp_path / "t").mkdir()
    run.write_results(con, tmp_path / "r", tmp_path / "t")
    with open(tmp_path / "r" / "waiting_by_topic.csv", encoding="utf-8", newline="") as f:
        row = next(r for r in csv.DictReader(f) if r["topic"] == "Street lights")
    assert (row["requests"], row["share_within_5"]) == ("4", "75.0")
    import json
    s = json.loads((tmp_path / "r" / "summary.json").read_text(encoding="utf-8"))
    assert (s["requests"], s["requests_with_closing_date"], s["last_closing_day"]) == (4, 3, "2025-07-15")
    assert (tmp_path / "t" / "city_feedback.csv").exists()


def test_holiday_list():
    with open(ROOT / "reference" / "holidays.csv", encoding="utf-8", newline="") as f:
        days = [date.fromisoformat(r["day"]) for r in csv.DictReader(f)]
    assert len(days) == len(set(days)) == 24
    assert [sum(d.year == y for d in days) for y in (2025, 2026)] == [12, 12]
    assert all(d.weekday() < 5 for d in days)
    # moving holidays, from the rule and not from the list
    def nth(y, m, weekday, n):
        first = date(y, m, 1)
        return date(y, m, 1 + (weekday - first.weekday()) % 7 + 7 * (n - 1))
    for y in (2025, 2026):
        assert {nth(y, 1, 0, 3), nth(y, 2, 0, 3), nth(y, 9, 0, 1), nth(y, 10, 0, 2), nth(y, 11, 3, 4)} <= set(days)
        assert date(y, 11, 1 + (0 - date(y, 11, 1).weekday()) % 7 + 1) in days  # Tuesday after the first Monday


def test_fetch_asks_for_the_right_months():
    import importlib.util
    spec = importlib.util.spec_from_file_location("fetch", ROOT / "scripts" / "fetch.py")
    fetch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fetch)
    assert (fetch.MONTHS[0], fetch.MONTHS[-1], len(fetch.MONTHS)) == ("2025-07", "2026-06", 12)
    assert (fetch.next_month("2025-12"), fetch.next_month("2025-11"), fetch.next_month("2026-06")) == ("2026-01", "2025-12", "2026-07")
    q = fetch.cases_query("2025-12-01", "2026-01-01")["$where"]
    assert "created_date>='2025-12-01" in q and "created_date<'2026-01-01" in q
    assert fetch.SURVEY_NOTES_QUERY["$where"] == fetch.SURVEY_QUERY["$where"] == "agency='DOT'"
    assert "created_date<'2026-07-01" in fetch.LIGHTS_QUERY["$where"] and "=10,'day 10'" in fetch.LIGHTS_QUERY["$select"]
    assert "date_extract_m(created_date)=3" in fetch.MARCH_QUERY["$where"]
