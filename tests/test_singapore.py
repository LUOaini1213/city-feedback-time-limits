"""Riders in two cities, and the figures that Singapore publishes."""
import csv
import importlib.util
import re

import pytest
from helpers import CAVE_IN, ROOT, case, one, pulse, pulse_with, rider_items, rows, run, study, wish

CASES = [case(CAVE_IN, "2025-07-14", "2025-07-15", n=50), case(CAVE_IN, "2025-07-14", "2025-07-30", n=30), case(CAVE_IN, "2025-07-14", None, n=20)]


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def reference(name):
    with open(ROOT / "reference" / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def result(name):
    with open(ROOT / "results" / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def item(con, ride, name):
    return one(con, f"FROM out_riders WHERE ride = '{ride}' AND item = '{name}'")


def pair(con, ride, a, b):
    return one(con, f"FROM out_rider_pairs WHERE ride = '{ride}' AND first_item IN ('{a}', '{b}') AND second_item IN ('{a}', '{b}')")


def test_satisfied_is_the_two_upper_bands_and_the_average_of_two_months():
    kept = [r for r in pulse_with() if not (r[2] == "Bus" and r[6] == "Wait Time")]
    con = study(CASES, singapore={("Bus", "Waiting time"): 77}, riders=[
        *kept, *pulse("Bus", "Wait Time", "2025-08", (15, 25, 50, 10)), *pulse("Bus", "Wait Time", "2025-09", (20, 30, 29, 21)),
        # none of these may count
        *pulse("Bus", "Wait Time", "2025-07", (0, 0, 0, 100)), *pulse("Bus", "Wait Time", "2025-11", (0, 0, 0, 100)),
        *pulse("Bus", "Wait Time", "2025-08", (0, 0, 0, 100), time_period="06:30 - 09:29"),
        *pulse("Bus", "Wait Time", "2025-08", (0, 0, 0, 100), bus_type="Local")])
    r = item(con, "Bus", "Waiting time")
    assert (r["new_york_august"], r["new_york_september"], r["new_york"]) == (60.0, 50.0, 55.0)
    assert (r["singapore"], r["gap"], r["gap_august"], r["gap_september"]) == (77, 22.0, 17.0, 27.0)


def test_buses_and_trains_are_not_mixed():
    con = study(CASES, riders=pulse_with(Bus_Travel_Time=(60, 60), Train_Travel_Time=(80, 80)))
    assert (item(con, "Bus", "Travel time")["new_york"], item(con, "Train", "Travel time")["new_york"]) == (60.0, 80.0)


def test_places_go_from_the_lowest_share_and_safety_gets_none():
    con = study(CASES, singapore={("Train", "Crowding"): 60, ("Train", "Waiting time"): 99}, riders=pulse_with(
        Train_Station_Cleanliness=(40, 40), Train_Crowding_on_Trains=(50, 50), Train_Wait_Time=(90, 90), Train_Safety_on_Trains=(20, 20)))
    places = {r["item"]: (r["place_singapore"], r["place_new_york"]) for r in rows(con, "FROM out_riders WHERE ride = 'Train'")}
    assert (places["Crowding"], places["Clean station"], places["Waiting time"]) == ((1, 2), (3, 1), (5, 5))
    assert places["Safety on the train"] == (None, None)
    assert not rows(con, "FROM out_rider_pairs WHERE first_item LIKE 'Safety%' OR second_item LIKE 'Safety%'")
    assert one(con, "SELECT count(*) AS n FROM out_rider_pairs")["n"] == 20  # 5 items make 10 pairs, twice


@pytest.mark.parametrize("waiting, crowding, new_york_says", [
    ((60, 60), (63, 63), "Waiting time"),     # exactly 3 points count
    ((60, 60), (62, 63), "too close"),        # 2.5 points do not
    ((60, 60), (70, 59), "too close"),        # far apart on average, but the months disagree
    ((70, 70), (60, 66), "Crowding"),
])
def test_two_items_differ_only_from_three_points_and_in_both_months(waiting, crowding, new_york_says):
    con = study(CASES, singapore={("Bus", "Waiting time"): 77, ("Bus", "Crowding"): 80},
                riders=pulse_with(Bus_Wait_Time=waiting, Bus_Crowding_on_Buses=crowding))
    p = pair(con, "Bus", "Waiting time", "Crowding")
    assert (p["less_happy_in_singapore"], p["less_happy_in_new_york"]) == ("Waiting time", new_york_says)
    assert p["result"] == {"Waiting time": "same order", "Crowding": "other way round", "too close": "too close to say"}[new_york_says]


def test_two_points_apart_in_singapore_is_too_close():
    con = study(CASES, singapore={("Bus", "Waiting time"): 78, ("Bus", "Crowding"): 80},
                riders=pulse_with(Bus_Wait_Time=(50, 50), Bus_Crowding_on_Buses=(60, 60)))
    assert pair(con, "Bus", "Waiting time", "Crowding")["less_happy_in_singapore"] == "too close"


def test_the_new_york_order_in_all_months():
    other_months = [r for month, station, crowding in (("2025-07", 60, 61), ("2025-11", 70, 66), ("2025-12", 60, 63)) for r in
                    pulse("Train", "Station Cleanliness", month, (0, 100 - station, station, 0)) +
                    pulse("Train", "Crowding on Trains", month, (0, 100 - crowding, crowding, 0))]
    noise = pulse("Train", "Station Cleanliness", "2026-01", time_period="06:30 - 09:29") + pulse("Train", "Crowding on Trains", "2026-01", time_period="06:30 - 09:29")
    con = study(CASES, riders=pulse_with(Train_Station_Cleanliness=(50, 50), Train_Crowding_on_Trains=(55, 60)) + other_months + noise)
    r = one(con, "FROM out_new_york_all_months WHERE less_happy = 'Clean station' AND happier = 'Crowding'")
    # August +5, September +10, July +1, November -4, December +3
    assert (r["months"], r["months_in_this_order"], r["months_3_points_apart"], r["smallest_difference"]) == (5, 4, 3, -4.0)
    # the comparison itself still uses two months only
    assert item(con, "Train", "Clean station")["new_york"] == 50.0
    assert not rows(con, "FROM out_new_york_all_months WHERE less_happy = 'too close'")


def test_wishes_are_the_average_of_the_two_months():
    wishes = [*wish("Train", "Cleaner Stations", "2025-08", 20), *wish("Train", "Cleaner Stations", "2025-09", 30),
              *wish("Train", "More Reliable Service", "2025-08", 44), *wish("Train", "More Reliable Service", "2025-09", 38),
              *wish("Bus", "Cleanliness", "2025-08", 10), *wish("Bus", "Cleanliness", "2025-09", 12),
              # none of these may count
              *wish("Train", "Cleaner Stations", "2025-07", 99), *wish("Train", "Cleaner Stations", "2025-08", 99, time_period="06:30 - 09:29"),
              *wish("Bus", "Cleanliness", "2025-08", 99, bus_type="Local")]
    con = study(CASES, riders=pulse_with() + wishes)
    assert [(r["ride"], r["wish"], r["share"], r["share_august"], r["share_september"], r["place"]) for r in rows(con, "FROM out_new_york_wishes")] == [
        ("Bus", "Cleanliness", 11.0, 10.0, 12.0, 1), ("Train", "More Reliable Service", 41.0, 44.0, 38.0, 1), ("Train", "Cleaner Stations", 25.0, 20.0, 30.0, 2)]
    for wrong in (wishes[1:], wishes + wishes[:1]):
        with pytest.raises(ValueError, match="wish"):
            study(CASES, riders=pulse_with() + wrong)


def test_words_on_the_page_fit_the_results():
    page = (ROOT / "docs" / "singapore.md").read_text(encoding="utf-8")
    wishes = {(r["ride"], r["wish"]): r["place"] for r in result("new_york_wishes.csv")}
    assert "Cleaner stations come fifth" in page and wishes["Train", "Cleaner Stations"] == "5"
    assert "choose waiting times, more than anything else" in page and wishes["Bus", "Wait Times"] == "1"
    assert "The list has no answer for crowding" in page and not [w for ride, w in wishes if ride == "Train" and "rowd" in w]
    months = result("new_york_all_months.csv")
    assert "in all 19 months" in page
    assert all(r["months_in_this_order"] == r["months"] == "19" for r in months if r["result"] == "other way round")
    assert {(r["less_happy"], r["happier"]) for r in months if r["result"] == "other way round"} == {
        ("Clean station", "Crowding"), ("Clean station", "Waiting time"), ("Clean vehicle", "Travel time")}


def test_points_by_chance():
    con = study(CASES)
    assert {r["points_by_chance"] for r in rows(con, "FROM out_rider_answers")} == {2.2}  # 1.96 * sqrt(0.5 * 0.5 / 2000)


def test_a_missing_month_or_band_stops_the_run():
    full = pulse_with()
    for wrong in ([r for r in full if not (r[6] == "Wait Time" and r[0].startswith("2025-09"))],
                  [r for r in full if not (r[6] == "Wait Time" and r[7] == "Dissatisfied")],
                  full + pulse("Bus", "Wait Time", "2025-08")):
        with pytest.raises(ValueError, match="four bands in both months"):
            study(CASES, riders=wrong)


@pytest.mark.parametrize("column, value", [("satisfied_second_reading", "78"), ("satisfied_measured_bar", "73.9"), ("satisfied_measured_bar", None)])
def test_two_readings_that_differ_stop_the_run(column, value):
    con = study(CASES)
    con.execute(f"UPDATE raw_singapore_riders SET {column} = $1 WHERE ride = 'Bus' AND item = 'Waiting time'", [value])
    assert any("two readings" in x for x in run.failed_checks(con))


def test_other_words_doubled_items_and_missing_sources_are_noticed():
    con = study(CASES)
    assert run.failed_checks(con) == []
    con.execute("UPDATE raw_singapore_feedback SET source_date = '' WHERE kind = 'Rating'")
    assert any("no source" in x for x in run.failed_checks(con))
    con.execute("INSERT INTO raw_singapore_riders SELECT * FROM raw_singapore_riders WHERE item = 'Crowding'")
    assert any("stands twice" in x for x in run.failed_checks(con))
    con.execute("UPDATE raw_singapore_riders SET singapore_words = 'Waiting time at the stop' WHERE item = 'Waiting time'")
    run.run_sql(con)
    assert any("same words" in x for x in run.failed_checks(con))


def test_new_york_stands_only_beside_the_two_close_figures():
    con = study(CASES)
    got = rows(con, "FROM out_singapore_feedback")
    assert [(r["number"], r["new_york_share"]) for r in got if r["new_york_share"] is not None] == [("60", 50.0), ("93", 80.0)]
    assert [r["kind"] for r in got[:3]] == ["Speed"] * 3 and all(r["new_york_note"] for r in got if r["kind"] in ("Speed", "Volume", "Rating"))


def test_the_typed_figures_fit_each_other():
    typed = reference("singapore_feedback.csv")
    for r in typed:
        assert (float(r["number"]) in [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", r["figure"])]) if r["number"] else not r["figure"]
        # these sites ask for permission before a link
        assert (r["site_allows_links"] == "no") == bool(re.search(r"//www\.(mot|mse|hdb|nea|pub|lta)\.gov\.sg/", r["address"])), r["what"]
    for ride in ("Bus", "Train"):
        lowest = [r for r in reference("singapore_riders.csv") if r["ride"] == ride and r["place_from_below"]]
        assert [r["place_from_below"] for r in lowest] == [str(n + 1) for n in range(len(lowest))]
        shares = [int(r["satisfied_first_reading"]) for r in lowest]
        assert shares == sorted(set(shares))
        rest = [int(r["satisfied_first_reading"]) for r in reference("singapore_riders.csv") if r["ride"] == ride and not r["place_from_below"]]
        assert min(rest) > max(shares)


def test_matching_list():
    items = rider_items()
    assert len(items) == 12 and sum(i["use"] == "match" for i in items) == 10
    assert {i["use"] for i in items if "Safety" in i["new_york_measure"]} == {"apart"}
    assert len({(i["ride"], i["new_york_measure"]) for i in items}) == 12


def test_the_page_links_only_where_the_site_allows_it():
    speed, table = script("check_numbers").speed_table(), script("check_numbers").singapore_table()
    assert "](https://www.mnd.gov.sg/" in table
    assert not re.search(r"(mot|mse|hdb|nea|pub|lta)\.gov\.sg", speed + table + (ROOT / "docs" / "singapore.md").read_text(encoding="utf-8"))
    assert "3 February 2026" in table and "**67.4%**" in speed and "**86.6%**" in speed
    # a figure stands in one of the two tables, never in both
    assert (speed.count("more than"), table.count("more than"), table.count("\n")) == (2, 0, 11)


def test_no_singapore_figures_in_the_dashboard_file():
    assert "Singapore" not in (ROOT / "tableau" / "city_feedback.csv").read_text(encoding="utf-8")


def test_fetch_gets_the_riders_from_the_state_site(tmp_path, monkeypatch):
    fetch, asked = script("fetch"), {}
    monkeypatch.setattr(fetch, "RAW", tmp_path)
    monkeypatch.setattr(fetch.time, "sleep", lambda s: None)

    class Reply:
        def __init__(self, url): self.url = url
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return self.url.encode()

    monkeypatch.setattr(fetch.urllib.request, "urlopen", lambda url, timeout: Reply(url))
    fetch.main()
    asked = {f.name: f.read_text() for f in tmp_path.iterdir()}
    assert asked["mta_pulse.csv"].startswith("https://data.ny.gov/resource/5754-yujh.csv?")
    assert asked["sla.csv"].startswith("https://data.cityofnewyork.us/resource/cs9t-e3x8.csv?")
    assert {n for n in asked if not n.startswith("cases_")} >= {f for f in run.RAW_FILES.values() if "*" not in f}
