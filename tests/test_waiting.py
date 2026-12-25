"""The four groups, the shares and the months."""
from helpers import CAVE_IN, LIGHT, POTHOLE, SIGNAL, case, one, rows, study


def mixed():
    return study([
        case(LIGHT, "2025-07-14", "2025-07-15", n=6),                          # 1 working day
        case(LIGHT, "2025-07-14", "2025-07-28", n=2),                          # 10 working days
        case(LIGHT, "2025-08-04", "2025-10-06", n=1),                          # long
        case(LIGHT, "2025-08-04", None, n=3),                                  # still open
        case(LIGHT, "2025-07-14", "2025-07-14", n=50, clock="same second"),
        case(LIGHT, "2025-07-14", "2025-07-10", n=7, clock="before"),
        case(LIGHT, "2025-07-14", "2025-07-14", n=4, clock="before"),          # same day, but earlier
        case(SIGNAL, "2025-07-14", "2025-07-14", n=8),                         # same day, a normal closing
    ])


def test_each_request_is_in_one_group():
    w = one(mixed(), "SELECT * FROM out_waiting_by_topic WHERE topic = 'Street lights'")
    assert w["requests"] == 73
    assert w["closed_same_second"] == 50
    assert w["closed_before_opened"] == 11
    assert w["no_closing_date"] == 3
    assert w["timed"] == 9
    assert w["counted"] == 12


def test_open_requests_stay_in_the_total():
    w = one(mixed(), "SELECT * FROM out_waiting_by_topic WHERE topic = 'Street lights'")
    assert w["share_within_5"] == 50.0         # 6 of 12, not 6 of 9
    assert w["share_within_14"] == 66.7        # 8 of 12
    assert w["share_no_closing_date"] == 25.0  # 3 of 12


def test_same_second_and_before_never_get_a_time():
    con = mixed()
    got = one(con, "SELECT count(days) AS d, count(working_days) AS w, count(weekdays) AS k FROM case_days WHERE state <> 'timed'")
    assert got == {"d": 0, "w": 0, "k": 0}


def test_same_day_is_not_same_second():
    w = one(mixed(), "SELECT * FROM out_waiting_by_topic WHERE topic = 'Traffic signals'")
    assert (w["timed"], w["within_5"], w["closed_same_second"], w["half_closed_in_days"]) == (8, 8, 0, 0)


def test_all_topics_is_the_sum():
    con = mixed()
    w = one(con, "SELECT * FROM out_waiting_by_topic WHERE topic = 'All topics'")
    assert (w["requests"], w["counted"], w["within_5"], w["share_within_5"]) == (81, 20, 14, 70.0)


def test_days_until_half_and_nine_in_ten_count_open_requests():
    closed = [case(LIGHT, "2025-07-14", f"2025-07-{14 + d}") for d in (1, 2, 3, 4)]
    con = study(closed + [case(LIGHT, "2025-07-14", None)])
    w = one(con, "SELECT * FROM out_waiting_by_topic WHERE topic = 'Street lights'")
    assert w["half_closed_in_days"] == 3            # the 3rd of 5, not the 2nd or 3rd of 4
    assert w["nine_in_ten_closed_in_days"] is None  # only 4 of 5 are closed


def test_month_is_the_month_of_opening():
    got = rows(mixed(), "SELECT month_opened, counted, share_within_5 FROM out_waiting_by_topic_month "
                        "WHERE topic = 'Street lights' ORDER BY 1")
    assert got == [{"month_opened": "2025-07", "counted": 8, "share_within_5": 75.0},
                   {"month_opened": "2025-08", "counted": 4, "share_within_5": 0.0}]


def test_detail_table_starts_at_100_counted_requests():
    con = study([case(POTHOLE, "2025-07-14", "2025-07-15", n=90), case(POTHOLE, "2025-07-14", None, n=10),
                 case(CAVE_IN, "2025-07-14", "2025-07-15", n=99),
                 case(CAVE_IN, "2025-07-14", "2025-07-14", n=5, clock="same second")])
    got = rows(con, "SELECT problem_and_detail, share_no_closing_date FROM out_waiting_by_detail")
    assert got == [{"problem_and_detail": "Street Condition / Pothole", "share_no_closing_date": 10.0}]


def test_other_ways_to_count():
    con = study([
        case(LIGHT, "2025-07-14", "2025-07-21", n=4),                          # 5 working days; 6 if the first day counts
        case(LIGHT, "2025-06-30", "2025-07-08", n=2),                          # 5 working days; 6 with the holiday
        case(LIGHT, "2025-07-14", "2025-07-15", n=1, status="Assigned"),
        case(LIGHT, "2025-07-14", None, n=3),
        case(LIGHT, "2025-07-14", "2025-07-14", n=10, clock="same second"),
    ])
    got = {r["rule"][0]: r["share_within_5"] for r in rows(con, "FROM out_other_ways_waiting WHERE topic = 'Street lights'")}
    assert got == {"1": 70.0,    # 7 of 10
                   "2": 100.0,   # 7 of 7
                   "3": 50.0,    # 5 of 10
                   "4": 10.0,    # 1 of 10
                   "5": 85.0,    # 17 of 20
                   "6": 60.0}    # 6 of 10
