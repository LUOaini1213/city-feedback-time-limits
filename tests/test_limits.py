"""Matching a request to a time limit, and closed within the limit or after it."""
import pytest
from helpers import CAVE_IN, DOT, LIGHT, LIMITS, POTHOLE, SIDEWALK, case, one, rows, study

FAR = case(LIGHT, "2025-07-01", "2026-06-01")  # sets the last closing day, so that nothing is too early


def verdicts(cases, **kw):
    con = study([*cases, FAR], **kw)
    return {r["n"]: r["verdict"] for r in rows(con, "SELECT n, verdict FROM judged WHERE topic <> 'Street lights'")}


def test_limits_are_calendar_days():
    got = verdicts([
        case(CAVE_IN, "2025-07-14", "2025-07-24", n=11),   # day 10 of 10
        case(CAVE_IN, "2025-07-14", "2025-07-25", n=12),   # day 11, but only 9 working days
        case(SIDEWALK, "2025-07-11", "2025-07-14", n=13),  # Friday to Monday: day 3 of 3
        case(SIDEWALK, "2025-07-11", "2025-07-15", n=14),  # day 4, but only 2 working days
        case(SIDEWALK, "2025-07-03", "2025-07-07", n=15),  # day 4, over a public holiday
        case(CAVE_IN, "2025-07-14", None, n=16),
    ])
    assert got == {11: "within the limit", 12: "closed after the limit", 13: "within the limit", 14: "closed after the limit", 15: "closed after the limit",
                   16: "still open after the limit"}


def test_the_kinder_reading_uses_working_days():
    con = study([FAR, case(SIDEWALK, "2025-07-11", "2025-07-15", n=60), case(SIDEWALK, "2025-07-11", "2025-07-17", n=40)])
    k = one(con, "FROM out_limits_by_kind")
    assert (k["judged"], k["after_limit"], k["share_within_limit"], k["share_within_limit_if_working_days"]) == (100, 100, 0.0, 60.0)
    r = one(con, "FROM out_other_ways_limits WHERE rule LIKE '2%' AND topic = 'All topics'")
    assert (r["judged"], r["share_within_limit"]) == (100, 60.0)


def test_no_limit_means_not_judged():
    con = study([FAR, case(POTHOLE, "2025-07-14", "2025-07-15", n=5), case(CAVE_IN, "2025-07-14", "2025-07-15", n=15)])
    t = one(con, "FROM out_limits_by_topic WHERE topic = 'Road condition'")
    assert (t["not_in_limits_table"], t["judged"], t["within_limit"], t["share_within_limit"], t["share_not_in_table"]) == (5, 15, 15, 100.0, 25.0)
    lights = one(con, "FROM out_limits_by_topic WHERE topic = 'Street lights'")
    assert (lights["judged"], lights["share_within_limit"]) == (0, None)
    assert {r["problem"]: r["limit_status"] for r in rows(con, "SELECT DISTINCT problem, limit_status FROM kinds WHERE limit_days IS NULL")} \
        == {"Street Light Condition": "problem not in the table", "Street Condition": "detail not in the table"}


def test_same_second_and_before_are_not_judged():
    got = verdicts([case(CAVE_IN, "2025-07-14", "2025-07-14", n=11, clock="same second"),
                    case(CAVE_IN, "2025-07-14", "2025-07-01", n=12, clock="before")])
    assert got == {11: "not judged: same second", 12: "not judged: closed before opened"}


def test_too_early_to_judge_drops_open_and_closed_alike():
    con = study([
        case(LIGHT, "2025-07-01", "2025-07-24"),            # the last closing day is 24 July
        case(CAVE_IN, "2025-07-13", None, n=11),            # limit ends 23 July: judged
        case(CAVE_IN, "2025-07-14", None, n=12),            # limit ends 24 July: too early
        case(CAVE_IN, "2025-07-14", "2025-07-15", n=13),    # closed, but opened on the same day as the one above
    ])
    got = {r["n"]: r["verdict"] for r in rows(con, "SELECT n, verdict FROM judged WHERE topic = 'Road condition'")}
    assert got == {11: "still open after the limit", 12: "too early to judge", 13: "too early to judge"}


@pytest.mark.parametrize("kind", [
    ("Street Condition", "Cave-in", None), ("Street Condition", "Cave-in", ""), ("Street Condition", "Cave-in", "n/a"),
    (" street condition ", "CAVE-IN", "N/A")])
def test_labels_match_in_spite_of_spaces_capitals_and_empty(kind):
    assert verdicts([case(kind, "2025-07-14", "2025-07-15", n=11)]) == {11: "within the limit"}


@pytest.mark.parametrize("kind", [("Street Condition", "Cave-in", "Large"), ("Street Condition", "Cave", "N/A"),
                                  ("Highway Condition", "Cave-in", "N/A")])
def test_all_three_labels_must_agree(kind):
    assert verdicts([case(kind, "2025-07-14", "2025-07-15", n=11)]) == {11: "not in the limits table"}


def test_limits_of_other_departments_are_not_used():
    other = [("Department of Sanitation", "Street Condition", "Pothole", "N/A", "4 days")]
    assert verdicts([case(POTHOLE, "2025-07-14", "2025-07-15", n=11)], limits=LIMITS + other) == {11: "not in the limits table"}


def test_two_limits_for_one_label_keep_the_longer_and_stop_the_run():
    limits = LIMITS + [(DOT, "Street Condition", "Cave-in", None, "9 days")]
    cases = [FAR, case(CAVE_IN, "2025-07-14", "2025-07-24", n=11)]
    con = study(cases, limits=limits, check=False)
    assert one(con, "SELECT limit_days FROM limits WHERE detail = 'cave-in'")["limit_days"] == 10
    with pytest.raises(ValueError, match="two different limits"):
        study(cases, limits=limits)


def test_a_limit_in_hours_stops_the_run():
    with pytest.raises(ValueError, match="not a number of days"):
        study([FAR], limits=[(DOT, "Street Condition", "Cave-in", None, "8 hours")])


def test_kinds_are_ranked_from_100_judged_requests():
    con = study([FAR, case(CAVE_IN, "2025-07-14", "2025-07-15", n=70), case(CAVE_IN, "2025-07-14", "2025-09-15", n=20),
                 case(CAVE_IN, "2025-07-14", None, n=10), case(SIDEWALK, "2025-07-14", None, n=99)])
    assert rows(con, "SELECT detail, judged, within_limit, closed_after_limit, open_after_limit, after_limit, share_within_limit FROM out_limits_by_kind") == [
        {"detail": "Cave-in", "judged": 100, "within_limit": 70, "closed_after_limit": 20, "open_after_limit": 10, "after_limit": 30, "share_within_limit": 70.0}]


def test_look_alikes_only_count_in_the_side_test():
    con = study([FAR, case(CAVE_IN, "2025-07-14", "2025-07-15", n=5), case(POTHOLE, "2025-07-14", "2025-09-15", n=5)], check=False)
    con.execute("INSERT INTO raw_look_alikes VALUES ('Street Condition', 'Pothole', '', 'Street Condition', 'Cave-in', 'N/A')")
    from helpers import run
    run.build(con)
    got = {r["rule"][0]: (r["judged"], r["share_within_limit"]) for r in rows(con, "FROM out_other_ways_limits WHERE topic = 'All topics'")}
    assert got["1"] == (5, 100.0)
    assert got["3"] == (10, 50.0)
