"""How many requests will each borough get next week, and which weeks are out of the ordinary?

Four topics in five boroughs, by week from Monday to Sunday. Everything is decided on the
years to 2025. 2026 is looked at once, at the end.

    python forecast/model.py            writes results/forecast_*.csv and forecast.json
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BOROUGHS = ["BRONX", "BROOKLYN", "MANHATTAN", "QUEENS", "STATEN ISLAND"]
TOPICS = ["Road condition", "Traffic signals", "Street lights", "Sidewalks and curbs"]
TEST = pd.Timestamp("2026-01-05")  # the first whole week of 2026
AHEAD = (1, 4)                     # weeks
SPREAD = 0.05                      # the band leaves out 5 % at each end
ALARM = 5                          # of the 20 series above their band in one week. By chance alone: 1 week in 400
PARAMS = {"learning_rate": 0.03, "num_leaves": 15, "min_data_in_leaf": 40, "feature_fraction": 0.7, "bagging_fraction": 0.7,
          "bagging_freq": 1, "verbose": -1, "seed": 7, "num_threads": 4, "deterministic": True}
ROUNDS = 300


def weekly(daily: pd.DataFrame, topic_of: dict[str, str]) -> pd.DataFrame:
    """weeks x (topic, borough), whole weeks only."""
    d = daily.assign(topic=daily.complaint_type.map(topic_of), day=pd.to_datetime(daily.day))
    d = d[d.topic.isin(TOPICS) & d.borough.isin(BOROUGHS)]
    d["week"] = d.day - pd.to_timedelta(d.day.dt.dayofweek, unit="D")
    w = d.pivot_table(index="week", columns=["topic", "borough"], values="n", aggfunc="sum", fill_value=0)
    w = w.reindex(pd.date_range(w.index[0], w.index[-1], freq="7D"), fill_value=0)
    days = pd.to_datetime(daily.day)
    whole = (w.index >= days.min()) & (w.index + pd.Timedelta(days=6) <= days.max())
    return w[whole]


def same_week_factor(w: pd.DataFrame, t: int, ahead: int) -> pd.Series:
    """How the coming week usually compares with the four weeks before today, in the earlier years."""
    ratios = []
    for back in (52, 104, 156):
        i = t + ahead - back
        if i - ahead - 3 >= 0:
            around = w.iloc[max(i - 1, 0):i + 2].mean()
            ratios.append((around + 1) / (w.iloc[i - ahead - 3:i - ahead + 1].mean() + 1))
    return sum(ratios) / len(ratios) if ratios else None


def table(w: pd.DataFrame, ahead: int) -> pd.DataFrame:
    """One row per week and series: what was known at the end of week t, and the count `ahead` weeks later."""
    rows = []
    for t in range(56, len(w) - ahead):
        last4, factor = w.iloc[t - 3:t + 1].mean(), same_week_factor(w, t, ahead)
        target = w.index[t + ahead]
        rows.append(pd.DataFrame({
            "week": target, "topic": w.columns.get_level_values(0), "borough": w.columns.get_level_values(1),
            "actual": w.iloc[t + ahead].to_numpy(), "last_week": w.iloc[t].to_numpy(), "mean_4": last4.to_numpy(),
            "last_year": w.iloc[t + ahead - 52].to_numpy(), "season": (last4 * factor).to_numpy(),
            "lag_1": w.iloc[t - 1].to_numpy(), "lag_2": w.iloc[t - 2].to_numpy(), "mean_13": w.iloc[t - 12:t + 1].mean().to_numpy(),
            "city_change": (w.iloc[t].groupby(level=0).sum() / (last4.groupby(level=0).sum() + 1)).reindex(w.columns.get_level_values(0)).to_numpy(),
            "of_year": target.isocalendar().week}))
    d = pd.concat(rows, ignore_index=True)
    d["topic_n"], d["borough_n"] = d.topic.map(TOPICS.index), d.borough.map(BOROUGHS.index)
    return d


FEATURES = ["r_last", "r_lag1", "r_lag2", "r_13", "r_year", "r_season", "size", "city_change", "of_year", "topic_n", "borough_n"]


def features(d: pd.DataFrame) -> pd.DataFrame:
    """Everything as a ratio to the last four weeks, so that a small and a large borough can share one model."""
    level = d.mean_4 + 1
    return pd.DataFrame({"r_last": np.log((d.last_week + 1) / level), "r_lag1": np.log((d.lag_1 + 1) / level), "r_lag2": np.log((d.lag_2 + 1) / level),
                         "r_13": np.log((d.mean_13 + 1) / level), "r_year": np.log((d.last_year + 1) / level), "r_season": np.log((d.season + 1) / level),
                         "size": np.log(level), "city_change": d.city_change, "of_year": d.of_year.astype(float), "topic_n": d.topic_n, "borough_n": d.borough_n})[FEATURES]


def fit(d: pd.DataFrame, quantile: float = 0.5) -> lgb.Booster:
    y = np.log((d.actual + 1) / (d.mean_4 + 1))
    data = lgb.Dataset(features(d), y, weight=np.sqrt(d.mean_4 + 1), categorical_feature=["topic_n", "borough_n"])
    return lgb.train({**PARAMS, "objective": "quantile", "alpha": quantile}, data, ROUNDS)


def predict(m: lgb.Booster, d: pd.DataFrame) -> np.ndarray:
    return np.exp(m.predict(features(d))) * (d.mean_4.to_numpy() + 1) - 1


def off_by(actual, guess) -> float:
    """Sum of the errors as a share of all requests."""
    return float(np.abs(actual - guess).sum() / actual.sum())


def judge(d: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, step: int, ahead: int) -> pd.DataFrame:
    """Walks through the weeks; every `step` weeks the model learns again from what was known by then."""
    out, weeks = [], sorted(d.week[(d.week >= start) & (d.week < end)].unique())
    for i in range(0, len(weeks), step):
        block = weeks[i:i + step]
        known = d[d.week <= pd.Timestamp(block[0]) - pd.Timedelta(weeks=ahead)]
        now = d[d.week.isin(block)].copy()
        for name, q in (("model", 0.5), ("low", SPREAD), ("high", 1 - SPREAD)):
            now[name] = predict(fit(known, q), now)
        out.append(now)
    return pd.concat(out, ignore_index=True)


def scores(r: pd.DataFrame) -> dict[str, float]:
    s = {k: round(off_by(r.actual, r[k]), 4) for k in ("last_week", "last_year", "mean_4", "season", "model")}
    s["above_band"], s["below_band"] = round(float((r.actual > r.high).mean()), 4), round(float((r.actual < r.low).mean()), 4)
    return s


def by_week(r: pd.DataFrame) -> pd.DataFrame:
    """The whole city by week: requests, forecast, and how many series were above their band."""
    g = r.assign(above=r.actual > r.high).groupby("week").agg(actual=("actual", "sum"), model=("model", "sum"), above=("above", "sum")).reset_index()
    return g.assign(alarm=g.above >= ALARM)


def main(test: bool = False) -> None:
    topic_of = {r["problem"]: r["topic"] for r in csv.DictReader(open(ROOT / "reference" / "topics.csv", encoding="utf-8"))}
    w = weekly(pd.read_csv(ROOT / "data" / "raw" / "daily_counts.csv"), topic_of)
    out = {"weeks": len(w), "first_week": str(w.index[0].date()), "last_week": str(w.index[-1].date()), "series": w.shape[1]}
    for ahead in AHEAD:
        d = table(w, ahead)
        before = judge(d, pd.Timestamp("2025-01-06"), TEST, 13, ahead)
        part = {"2025": scores(before), "2025_alarms": [str(w.date()) for w in by_week(before).query("alarm").week]}
        if test:
            r = judge(d, TEST, pd.Timestamp("2027-01-01"), 4, ahead)
            part["2026"] = scores(r)
            part["2026_alarms"] = [str(w.date()) for w in by_week(r).query("alarm").week]
            by_week(r).round(1).to_csv(ROOT / "results" / f"forecast_weeks_{ahead}w.csv", index=False, lineterminator="\n")
            part["2026_by_topic"] = {k: scores(g) for k, g in r.groupby("topic")}
            r.drop(columns=["topic_n", "borough_n"]).round(2).to_csv(ROOT / "results" / f"forecast_{ahead}w.csv", index=False, lineterminator="\n")
        out[f"{ahead}_ahead"] = part
        print(ahead, json.dumps(part, indent=1), flush=True)
    if test:
        (ROOT / "results" / "forecast.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    import sys
    main(test="--test" in sys.argv)
