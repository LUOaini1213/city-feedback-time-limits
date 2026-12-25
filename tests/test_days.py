"""Counting days. Every answer below was worked out by hand on a calendar.

    July 2025:  Mo 7  Tu 8  We 9  Th 10  Fr 11  Sa 12  Su 13  Mo 14 ... Friday 4 July is a public holiday.
"""
import pytest
from helpers import LIGHT, case, one, study

WORKED = [
    # opened,      closed,       days, working days, why
    ("2025-07-14", "2025-07-14", 0, 0, "same day"),
    ("2025-07-14", "2025-07-15", 1, 1, "Monday to Tuesday"),
    ("2025-07-11", "2025-07-14", 3, 1, "Friday to Monday: the weekend does not count"),
    ("2025-07-12", "2025-07-14", 2, 1, "Saturday to Monday"),
    ("2025-07-12", "2025-07-13", 1, 0, "Saturday to Sunday"),
    ("2025-07-11", "2025-07-12", 1, 0, "Friday to Saturday"),
    ("2025-07-03", "2025-07-07", 4, 1, "Thursday to Monday over Independence Day"),
    ("2025-07-03", "2025-07-04", 1, 0, "closed on a public holiday"),
    ("2025-07-14", "2025-07-21", 7, 5, "a full week"),
    ("2025-07-14", "2025-08-01", 18, 14, "Monday to Friday, two weeks and four days later"),
    ("2025-11-26", "2025-12-01", 5, 2, "over Thanksgiving Day: Friday and Monday count"),
    ("2025-12-24", "2026-01-02", 9, 5, "over Christmas and New Year: 26, 29, 30, 31 December and 2 January"),
    ("2026-06-30", "2026-07-06", 6, 3, "Friday 3 July 2026 is the observed holiday"),
    ("2025-11-03", "2025-11-12", 9, 5, "Election Day and Veterans Day do not count"),
    ("2026-06-30", "2026-07-03", 3, 2, "closed on the observed holiday: only 1 and 2 July count"),
]


@pytest.fixture(scope="module")
def con():
    return study([case(LIGHT, a, b, n=i + 1) for i, (a, b, *_) in enumerate(WORKED)])


@pytest.mark.parametrize("i", range(len(WORKED)), ids=[w[4] for w in WORKED])
def test_worked_days(con, i):
    row = one(con, f"SELECT days, working_days FROM case_days WHERE n = {i + 1}")
    assert (row["days"], row["working_days"]) == WORKED[i][2:4]


def test_weekdays_ignore_the_holiday(con):
    # Thursday 3 July to Monday 7 July: Friday and Monday, if the holiday is ignored
    assert one(con, "SELECT weekdays FROM case_days WHERE n = 7")["weekdays"] == 2


def test_edges_of_5_and_14_working_days():
    con = study([
        case(LIGHT, "2025-07-14", "2025-07-21", n=1),     # 5 working days
        case(LIGHT, "2025-07-14", "2025-07-22", n=10),    # 6
        case(LIGHT, "2025-07-14", "2025-08-01", n=100),   # 14
        case(LIGHT, "2025-07-14", "2025-08-04", n=1000),  # 15
    ])
    w = one(con, "SELECT * FROM out_waiting_by_topic WHERE topic = 'Street lights'")
    assert (w["within_5"], w["within_14"], w["counted"]) == (1, 111, 1111)
    assert (w["share_within_5"], w["share_within_14"]) == (0.1, 10.0)
