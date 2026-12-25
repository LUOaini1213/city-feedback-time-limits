"""Survey answers and closing notes."""
import pytest
from helpers import CAVE_IN, LIGHT, POTHOLE, SIDEWALK, SIGNAL, answer, case, one, rows, study

NOT_FIXED = "The Agency did not correct the issue."
REOPEN = "The Agency did not correct the issue and this Service Request should be reopened."
SLOW = "The Agency corrected the issue, but they took too long to respond."
UPDATES = "Status updates were unhelpful, inaccurate, incomplete, and/or confusing."
BASE = [case(CAVE_IN, "2025-07-14", "2025-07-15", n=50), case(LIGHT, "2025-07-14", "2025-07-15", n=50)]


def test_same_twelve_months_and_same_department():
    con = study(BASE, survey=[
        answer(CAVE_IN, 2025, 6, "Agree", n=1000),
        answer(CAVE_IN, 2025, 7, "Agree", n=1),
        answer(CAVE_IN, 2026, 6, "Agree", n=2),
        answer(CAVE_IN, 2026, 7, "Agree", n=1000),
        answer(CAVE_IN, 2025, 9, "Agree", n=1000, agency="NYPD"),
    ])
    assert one(con, "FROM out_survey_by_topic WHERE topic = 'All topics'")["answers"] == 3


def test_unhappy_means_disagree_or_strongly_disagree():
    con = study(BASE, survey=[
        answer(CAVE_IN, 2025, 9, "Strongly Disagree", NOT_FIXED, n=3), answer(CAVE_IN, 2025, 9, "Disagree", SLOW, n=1),
        answer(CAVE_IN, 2025, 9, "Neutral", n=2), answer(CAVE_IN, 2025, 9, "Agree", n=1),
        answer(CAVE_IN, 2025, 9, "Strongly Agree", n=3)])
    s = one(con, "FROM out_survey_by_topic WHERE topic = 'Road condition'")
    assert (s["answers"], s["unhappy"], s["neutral"], s["happy"], s["share_unhappy"]) == (10, 4, 2, 4, 40.0)
    assert s["answers_per_100_requests"] == 20.0


def test_answers_about_a_kind_that_nobody_requested_are_left_out():
    leaflet = ("DOT Literature Request", "N/A", "N/A")
    con = study(BASE, survey=[answer(leaflet, 2025, 9, "Agree", n=6), answer(CAVE_IN, 2025, 9, "Agree", n=1),
                              answer(CAVE_IN, 2025, 9, "Disagree", NOT_FIXED, n=3)])
    s = one(con, "FROM out_survey_by_topic WHERE topic = 'All topics'")
    assert (s["answers"], s["share_unhappy"]) == (4, 75.0)
    summary = dict(con.execute("FROM summary").fetchall())
    assert (summary["survey_answers_left_out"], summary["share_unhappy_if_none_left_out"]) == (6, 30.0)


def test_a_topic_without_answers_is_shown_with_zero():
    con = study(BASE, survey=[answer(CAVE_IN, 2025, 9, "Agree")])
    s = one(con, "FROM out_survey_by_topic WHERE topic = 'Street lights'")
    assert (s["answers"], s["share_unhappy"], s["requests_opened"]) == (0, None, 50)


def test_reasons_are_shares_of_the_unhappy_in_the_same_topic():
    con = study(BASE + [case(SIDEWALK, "2025-07-14", "2025-07-15")], survey=[
        answer(CAVE_IN, 2025, 9, "Disagree", NOT_FIXED, n=2), answer(CAVE_IN, 2025, 9, "Strongly Disagree", REOPEN, n=4),
        answer(CAVE_IN, 2025, 9, "Strongly Disagree", None, n=1), answer(CAVE_IN, 2025, 9, "Disagree", UPDATES, n=1),
        answer(CAVE_IN, 2025, 9, "Agree", n=100), answer(SIDEWALK, 2025, 9, "Disagree", SLOW, n=2)])
    got = {r["reason"]: r["share_of_unhappy"] for r in rows(con, "FROM out_survey_reasons WHERE topic = 'Road condition'")}
    assert got == {"Not fixed, please reopen": 50.0, "Not fixed": 25.0, "No reason given": 12.5, "Updates unclear or wrong": 12.5}
    s = dict(con.execute("FROM summary").fetchall())
    assert (s["unhappy_not_fixed_share"], s["unhappy_fixed_but_slow_share"], s["unhappy_updates_share"]) == (60.0, 20.0, 10.0)


def test_an_unknown_reason_stops_the_run():
    with pytest.raises(ValueError, match="reasons.csv"):
        study(BASE, survey=[answer(CAVE_IN, 2025, 9, "Disagree", "A new reason")])


NOTES = [
    ("Service Request status for this request is available on the Department of Transportation's website.", "Only points to a website"),
    ("The Department of Transportation determined that this complaint is a duplicate of a previously filed complaint.", "Says it repeats an earlier report"),
    ("The Department of Transportation inspected this complaint and repaired the problem.", "Says the problem was fixed"),
    ("The Department of Transportation inspected this complaint and did not find the reported problem.", "Looked, found nothing to do"),
    # two hits: the earlier step wins
    ("The Department of Transportation (DOT) could not find the problem you reported. Will inspect again.", "Looked, found nothing to do"),
    ("sent notice to responsible party, and TEMPORARY REPAIRS WERE MADE. It will be repaired.", "Says the problem was fixed"),
    ("The Department of Transportation will inspect the complaint location.", "Passed on, or work still to come"),
    ("The Department of Transportation referred this complaint to the Inspections Unit for further action.", "Passed on, or work still to come"),
    ("Please see the Notes to Customer for details.", "Other or unclear"),
    (None, "Other or unclear"),
]


def test_kind_of_note():
    cases = [case(SIGNAL, "2025-07-14", "2025-07-15", n=sum(range(1, len(NOTES) + 1)))]
    con = study(cases, notes=[(SIGNAL[0], "normal", text, str(i + 1)) for i, (text, _) in enumerate(NOTES)])
    got = {r["n"]: r["kind"] for r in rows(con, "SELECT n, kind FROM notes")}
    assert got == {i + 1: kind for i, (_, kind) in enumerate(NOTES)}


def test_note_shares_are_within_topic_and_group():
    cases = [case(SIGNAL, "2025-07-14", "2025-07-15", n=4), case(SIGNAL, "2025-07-14", "2025-07-14", n=6, clock="same second")]
    con = study(cases, notes=[(SIGNAL[0], "normal", NOTES[0][0], "1"), (SIGNAL[0], "normal", NOTES[2][0], "3"),
                              (SIGNAL[0], "same second", NOTES[1][0], "6")])
    got = {(r["state"], r["kind"]): r["share"] for r in rows(con, "FROM out_closing_notes WHERE topic = 'Traffic signals'")}
    assert got == {("timed", "Only points to a website"): 25.0, ("timed", "Says the problem was fixed"): 75.0,
                   ("same second", "Says it repeats an earlier report"): 100.0}


def test_unhappy_by_closing_note():
    fixed, nothing, leaflet = NOTES[2][0], NOTES[3][0], ("DOT Literature Request", "N/A", "N/A")
    survey = [answer(CAVE_IN, 2025, 9, "Agree", n=4), answer(CAVE_IN, 2025, 9, "Disagree", NOT_FIXED, n=3),
              answer(CAVE_IN, 2025, 9, "Strongly Disagree", NOT_FIXED, n=2), answer(CAVE_IN, 2025, 9, "Neutral", n=1),
              answer(CAVE_IN, 2025, 6, "Agree", n=100), answer(leaflet, 2025, 9, "Agree", n=100)]
    con = study(BASE, survey=survey, survey_notes=[
        (CAVE_IN[0], "2025", "9", "Agree", fixed, "3"), (CAVE_IN[0], "2025", "9", "Disagree", fixed, "1"),
        (CAVE_IN[0], "2025", "9", "Agree", nothing, "1"), (CAVE_IN[0], "2025", "9", "Disagree", nothing, "2"),
        (CAVE_IN[0], "2025", "9", "Strongly Disagree", nothing, "2"), (CAVE_IN[0], "2025", "9", "Neutral", None, "1"),
        (CAVE_IN[0], "2025", "6", "Agree", fixed, "100"), (leaflet[0], "2025", "9", "Agree", fixed, "100")])
    got = {r["closing_note"]: (r["answers"], r["unhappy"], r["share_unhappy"]) for r in rows(con, "FROM out_survey_by_note WHERE topic = 'All topics'")}
    assert got == {"Says the problem was fixed": (4, 1, 25.0), "Looked, found nothing to do": (5, 4, 80.0), "Other or unclear": (1, 0, 0.0)}


def test_who_is_asked():
    bridge = ("Bridge Condition", "Pothole", "N/A")
    con = study([case(POTHOLE, "2025-07-14", None, n=30), case(LIGHT, "2025-07-14", None, n=10), case(SIGNAL, "2025-07-14", None, n=20),
                 case(CAVE_IN, "2025-07-14", "2025-07-15", n=30), case(bridge, "2025-07-14", "2025-07-15", n=10)],
                survey=[answer(CAVE_IN, 2025, 9, "Agree", n=1), answer(bridge, 2025, 9, "Agree", n=2)])
    got = [(r["requests"], r["share_of_requests"], r["answers"], r["answers_per_100_requests"]) for r in rows(con, "FROM out_who_is_asked")]
    assert sorted(got) == [(40, 40.0, 3, 7.5), (60, 60.0, 0, 0.0)]
