"""forecast/model.py on made-up counts, and docs/next_week.md against the results."""
import importlib.util
import json
import re

import numpy as np
import pandas as pd
import pytest
from helpers import ROOT

pytest.importorskip("lightgbm")
spec = importlib.util.spec_from_file_location("forecast_model", ROOT / "forecast" / "model.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def made_up(weeks=130, seed=1):
    rng = np.random.default_rng(seed)
    index = pd.date_range("2022-01-03", periods=weeks, freq="7D")
    columns = pd.MultiIndex.from_product([m.TOPICS, m.BOROUGHS], names=["topic", "borough"])
    season = 100 + 60 * np.sin(np.arange(weeks) * 2 * np.pi / 52)
    return pd.DataFrame(rng.poisson(season[:, None] * np.ones(len(columns))), index=index, columns=columns)


def test_weeks_run_from_monday_and_half_weeks_are_left_out():
    days = pd.date_range("2024-01-03", "2024-01-23")  # a Wednesday to a Tuesday
    daily = pd.DataFrame({"day": days, "complaint_type": "Street Condition", "borough": "BRONX", "n": 1})
    w = m.weekly(daily, {"Street Condition": "Road condition"})
    assert [str(d.date()) for d in w.index] == ["2024-01-08", "2024-01-15"] and (w["Road condition"]["BRONX"] == 7).all()


@pytest.mark.parametrize("ahead", m.AHEAD)
def test_a_row_knows_nothing_after_its_own_week(ahead):
    """Change every count after week t: the inputs for the forecast made in week t must stay the same."""
    w, t = made_up(), 100
    changed = w.copy()
    changed.iloc[t + 1:] *= 7
    target = w.index[t + ahead]
    a, b = (m.features(d[d.week == target].reset_index(drop=True)) for d in (m.table(w, ahead), m.table(changed, ahead)))
    assert len(a) == 20 and a.equals(b)


def test_the_model_learns_only_from_weeks_that_were_over(monkeypatch):
    d, seen = m.table(made_up(), 4), []

    def fake_fit(known, quantile=0.5):
        seen.append(known.week.max())
    monkeypatch.setattr(m, "fit", fake_fit)
    monkeypatch.setattr(m, "predict", lambda model, now: np.zeros(len(now)))
    start = d.week.max() - pd.Timedelta(weeks=8)
    m.judge(d, start, pd.Timestamp("2030-01-01"), 4, 4)
    assert seen[0] == start - pd.Timedelta(weeks=4)  # four weeks ahead: the last known week is four weeks back


def test_the_season_guess_follows_the_season():
    w = made_up(210)
    d = m.table(w, 4)
    d = d[d.week >= w.index[160]]
    assert m.off_by(d.actual, d.season) < m.off_by(d.actual, d.last_week)


def test_an_alarm_needs_five_of_the_twenty():
    r = pd.DataFrame({"week": ["a"] * 20 + ["b"] * 20, "actual": [9] * 5 + [1] * 15 + [9] * 4 + [1] * 16, "model": 1.0, "high": 5.0})
    assert m.by_week(r).alarm.tolist() == [True, False]


def test_the_page_says_what_the_results_say():
    text = (ROOT / "docs" / "next_week.md").read_text(encoding="utf-8")
    r = json.loads((ROOT / "results" / "forecast.json").read_text(encoding="utf-8"))
    for ahead in m.AHEAD:
        for year in ("2025", "2026"):
            s = r[f"{ahead}_ahead"][year]
            row = " | ".join(f"{s[k]:.1%}" for k in ("last_week", "last_year", "mean_4", "season", "model"))
            assert f"| {ahead} | {year} | {row} |" in text
    for week in r["1_ahead"]["2026_alarms"]:
        assert f"{int(week[8:])} {pd.Timestamp(week):%B}" in text
    assert re.search(rf"\b{len(r['1_ahead']['2025_alarms'])} of the 52 weeks of 2025", text)


def test_the_page_names_the_peak():
    r = pd.read_csv(ROOT / "results" / "forecast_4w.csv")
    g = r[r.topic == "Road condition"].groupby("week").actual.sum()
    day = pd.Timestamp(g.idxmax())
    assert f"to {g.max():,.0f} in the week of {day.day} {day:%B}" in (ROOT / "docs" / "next_week.md").read_text(encoding="utf-8")
